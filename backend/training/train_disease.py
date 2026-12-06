"""Train the crop-disease image classifier.

Data (all real, public, citable):
  * PlantVillage colour images (Hughes & Salathe 2015; Mohanty et al. 2016) - 54,305 images,
    38 classes, official train/test split files from the dataset authors (hf: mohanty/PlantVillage).
  * Rice Leaf Disease Image Samples, Odisha, India (Sethy et al. 2020, Computers & Electronics
    in Agriculture 175:105527; Mendeley Data doi:10.17632/fwcj7stb8r) - 5,932 images, 4 classes.

Usage:  python train_disease.py --arch convnext_tiny.fb_in22k_ft_in1k --epochs 6
"""
from __future__ import annotations

import argparse
import io
import json
import random
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from torch.utils.data import DataLoader, Dataset

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.config import MODELS_DIR, RAW_DIR  # noqa: E402

PV_ROOT = RAW_DIR / "plantvillage"
RICE_PARQUET = RAW_DIR / "rice_india" / "data" / "train-00000-of-00001.parquet"
RICE_DIR = RAW_DIR / "rice_india" / "images"
RICE_CLASSES = {0: "Rice___Bacterial_leaf_blight", 1: "Rice___Leaf_blast", 2: "Rice___Brown_spot", 3: "Rice___Tungro"}


def prepare_rice(seed: int = 42, test_frac: float = 0.15):
    """Decode the parquet once into JPEG folders and create a stratified split file."""
    split_file = RICE_DIR / "split.json"
    if split_file.exists():
        return json.loads(split_file.read_text())
    import pandas as pd

    df = pd.read_parquet(RICE_PARQUET)
    rng = random.Random(seed)
    split = {"train": [], "test": []}
    for lab, grp in df.groupby("label"):
        cname = RICE_CLASSES[int(lab)]
        (RICE_DIR / cname).mkdir(parents=True, exist_ok=True)
        idx = list(grp.index)
        rng.shuffle(idx)
        n_test = int(round(len(idx) * test_frac))
        for k, i in enumerate(idx):
            img = Image.open(io.BytesIO(df.loc[i, "image"]["bytes"])).convert("RGB")
            p = RICE_DIR / cname / f"{i:05d}.jpg"
            img.save(p, quality=95)
            split["test" if k < n_test else "train"].append([str(p), cname])
    split_file.write_text(json.dumps(split))
    return split


def load_items():
    train, test = [], []
    for name, bucket in (("color_train.txt", train), ("color_test.txt", test)):
        for line in (PV_ROOT / "splits" / name).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            cls = line.split("/")[2]
            bucket.append([str(PV_ROOT / line), cls])
    rice = prepare_rice()
    train += rice["train"]
    test += rice["test"]
    return train, test


class ImgDS(Dataset):
    def __init__(self, items, classes, tf):
        self.items, self.tf = items, tf
        self.cidx = {c: i for i, c in enumerate(classes)}

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        p, c = self.items[i]
        img = Image.open(p).convert("RGB")
        return self.tf(img), self.cidx[c]


def build_tfs(size=224):
    from torchvision.transforms import v2 as T

    mean, std = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)
    train_tf = T.Compose([
        T.RandomResizedCrop(size, scale=(0.45, 1.0), ratio=(0.75, 1.33)),
        T.RandomHorizontalFlip(), T.RandomVerticalFlip(p=0.2),
        T.RandomApply([T.RandomRotation(25)], p=0.4),
        T.ColorJitter(0.35, 0.35, 0.3, 0.04),
        T.RandomApply([T.GaussianBlur(5, sigma=(0.1, 2.0))], p=0.25),
        T.RandomGrayscale(p=0.03),
        T.PILToTensor(), T.ToDtype(torch.float32, scale=True), T.Normalize(mean, std),
        T.RandomErasing(p=0.2, scale=(0.02, 0.12)),
    ])
    test_tf = T.Compose([T.Resize(int(size * 256 / 224)), T.CenterCrop(size), T.PILToTensor(),
                         T.ToDtype(torch.float32, scale=True), T.Normalize(mean, std)])
    return train_tf, test_tf


@torch.no_grad()
def evaluate(model, loader, device):
    model.eval()
    preds, gold = [], []
    for x, y in loader:
        x = x.to(device, non_blocking=True).to(memory_format=torch.channels_last)
        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=device == "cuda"):
            logits = model(x)
        preds.append(logits.argmax(1).cpu())
        gold.append(y)
    return torch.cat(preds).numpy(), torch.cat(gold).numpy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arch", default="convnext_tiny.fb_in22k_ft_in1k")
    ap.add_argument("--epochs", type=int, default=6)
    ap.add_argument("--bs", type=int, default=64)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", default="disease")
    ap.add_argument("--limit", type=int, default=0, help="debug: subsample train")
    args = ap.parse_args()

    import timm
    from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

    torch.manual_seed(0); random.seed(0); np.random.seed(0)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    train_items, test_items = load_items()
    classes = sorted({c for _, c in train_items})
    print(f"classes={len(classes)} train={len(train_items)} test={len(test_items)}", flush=True)
    # hold out 5% of train for model selection
    rng = random.Random(1)
    rng.shuffle(train_items)
    n_val = int(0.05 * len(train_items))
    val_items, train_items = train_items[:n_val], train_items[n_val:]
    if args.limit:
        train_items = train_items[: args.limit]

    train_tf, test_tf = build_tfs()
    train_dl = DataLoader(ImgDS(train_items, classes, train_tf), batch_size=args.bs, shuffle=True, drop_last=True,
                          num_workers=args.workers, pin_memory=False, persistent_workers=args.workers > 0)
    # evaluation loaders are created lazily with few workers to keep RAM low on a 16 GB laptop
    val_dl = DataLoader(ImgDS(val_items, classes, test_tf), batch_size=96, num_workers=2)
    test_dl = DataLoader(ImgDS(test_items, classes, test_tf), batch_size=96, num_workers=2)

    model = timm.create_model(args.arch, pretrained=True, num_classes=len(classes), drop_path_rate=0.1)
    model = model.to(device).to(memory_format=torch.channels_last)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.05)
    steps = args.epochs * len(train_dl)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=args.lr, total_steps=steps, pct_start=0.08, anneal_strategy="cos")
    crit = nn.CrossEntropyLoss(label_smoothing=0.1)
    out_dir = MODELS_DIR / args.out
    out_dir.mkdir(parents=True, exist_ok=True)

    best, history = -1.0, []
    t0 = time.time()
    for ep in range(args.epochs):
        model.train()
        run_loss, n = 0.0, 0
        for it, (x, y) in enumerate(train_dl):
            x = x.to(device, non_blocking=True).to(memory_format=torch.channels_last)
            y = y.to(device, non_blocking=True)
            with torch.autocast("cuda", dtype=torch.bfloat16, enabled=device == "cuda"):
                loss = crit(model(x), y)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            opt.step(); sched.step()
            run_loss += loss.item() * len(y); n += len(y)
            if it % 100 == 0:
                print(f"ep{ep} it{it}/{len(train_dl)} loss={run_loss / n:.4f} {time.time() - t0:.0f}s", flush=True)
        p, g = evaluate(model, val_dl, device)
        acc = accuracy_score(g, p)
        history.append({"epoch": ep, "train_loss": run_loss / n, "val_acc": acc})
        print(f"== epoch {ep} train_loss={run_loss / n:.4f} val_acc={acc:.4f}", flush=True)
        if acc > best:
            best = acc
            torch.save({k: v.half() for k, v in model.state_dict().items()}, out_dir / "model.pt")

    model.load_state_dict({k: v.float() for k, v in torch.load(out_dir / "model.pt").items()})
    p, g = evaluate(model, test_dl, device)
    rep = classification_report(g, p, labels=list(range(len(classes))), target_names=classes, output_dict=True, zero_division=0)
    metrics = {
        "arch": args.arch, "epochs": args.epochs, "train_images": len(train_items), "val_images": len(val_items),
        "test_images": len(test_items), "num_classes": len(classes), "test_accuracy": accuracy_score(g, p),
        "test_macro_f1": f1_score(g, p, average="macro"), "test_weighted_f1": f1_score(g, p, average="weighted"),
        "per_class": {c: {"precision": rep[c]["precision"], "recall": rep[c]["recall"], "f1": rep[c]["f1-score"], "support": rep[c]["support"]} for c in classes},
        "confusion_matrix": confusion_matrix(g, p, labels=list(range(len(classes)))).tolist(),
        "history": history, "train_minutes": (time.time() - t0) / 60,
        "test_class_counts": dict(Counter(c for _, c in test_items)),
    }
    (out_dir / "classes.json").write_text(json.dumps(classes, indent=1))
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=1))
    print(json.dumps({k: metrics[k] for k in ("arch", "test_accuracy", "test_macro_f1", "train_minutes")}, indent=1), flush=True)


if __name__ == "__main__":
    main()
