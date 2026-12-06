"""Fine-tune MuRIL (google/muril-base-cased; Khanuja et al. 2021) for the NLU layer.

--task joint : one encoder, two heads - utterance intent ([CLS]) + agricultural NER (first sub-word of
               each word). Trained on KCC queries (confident-learning cleaned) + MASSIVE utterances.
--task lid   : token-level Hindi/English LID on HingLID (compared with the CRF / char n-gram baselines).

Usage: python train_nlu.py --task joint --epochs 2
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.config import CACHE_DIR, EVAL_DIR, MODELS_DIR, NLU_BACKBONE, RAW_DIR  # noqa: E402
from bhasha.nlu.ner_metrics import evaluate as ner_eval  # noqa: E402

D = CACHE_DIR / "kcc"


class JointModel(nn.Module):
    def __init__(self, backbone: str, n_intents: int, n_tags: int, dropout: float = 0.1):
        super().__init__()
        from transformers import AutoModel

        self.enc = AutoModel.from_pretrained(backbone)
        h = self.enc.config.hidden_size
        self.drop = nn.Dropout(dropout)
        self.intent = nn.Linear(h, n_intents) if n_intents else None
        self.ner = nn.Linear(h, n_tags) if n_tags else None

    def forward(self, input_ids, attention_mask):
        out = self.enc(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        il = self.intent(self.drop(out[:, 0])) if self.intent is not None else None
        tl = self.ner(self.drop(out)) if self.ner is not None else None
        return il, tl


def encode(tok, words_list, tags_list, tag2id, max_len=64):
    enc = tok(words_list, is_split_into_words=True, truncation=True, max_length=max_len, padding=False)
    labels = []
    for b, tags in enumerate(tags_list):
        wid = enc.word_ids(b)
        lab, prev = [], None
        for w in wid:
            if w is None or w == prev:
                lab.append(-100)
            else:
                lab.append(tag2id.get(tags[w], 0) if tags is not None else -100)
            prev = w
        labels.append(lab)
    return enc["input_ids"], labels


def batches(items, bs, shuffle, seed=0):
    idx = list(range(len(items)))
    if shuffle:
        random.Random(seed).shuffle(idx)
    else:  # length-sorted for fast evaluation
        idx.sort(key=lambda i: len(items[i][0]))
    for s in range(0, len(idx), bs):
        yield [items[i] for i in idx[s:s + bs]]


def collate(batch, pad_id, device):
    L = max(len(b[0]) for b in batch)
    ids = torch.full((len(batch), L), pad_id, dtype=torch.long)
    att = torch.zeros((len(batch), L), dtype=torch.long)
    lab = torch.full((len(batch), L), -100, dtype=torch.long)
    for i, b in enumerate(batch):
        n = len(b[0])
        ids[i, :n] = torch.tensor(b[0]); att[i, :n] = 1; lab[i, :n] = torch.tensor(b[1])
    y = torch.tensor([b[2] for b in batch], dtype=torch.long)
    return ids.to(device), att.to(device), lab.to(device), y.to(device)


def decode_tags(logits, labels, id2tag):
    """Predicted tag per word (first sub-word positions = where labels != -100 in the gold layout)."""
    out = []
    pred = logits.argmax(-1).cpu().numpy()
    lab = labels.cpu().numpy()
    for p, l in zip(pred, lab):
        out.append([id2tag[int(x)] for x, m in zip(p, l) if m != -100])
    return out


def fix_bio(tags):
    out, prev = [], "O"
    for t in tags:
        if t.startswith("I-") and prev[2:] != t[2:]:
            t = "B-" + t[2:]
        out.append(t); prev = t
    return out


def load_jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def joint_data():
    from bhasha.nlu.gazetteer import Gazetteer
    from bhasha.text.normalize import tokenize

    ner = {}
    for sp in ("train", "dev", "test"):
        for r in load_jsonl(D / f"ner_{sp}.jsonl"):
            ner[" ".join(r["tokens"])] = r["tags"]
    gaz = Gazetteer()

    def rows(paths):
        out = []
        for p in paths:
            if not Path(p).exists():
                continue
            for r in load_jsonl(p):
                toks = [t for t in tokenize(r["text"]) if t.kind != "punct"][:60]
                if not toks:
                    continue
                words = [t.text for t in toks]
                tags = ner.get(" ".join(words))
                if tags is None:
                    tags = ["O"] * len(words)
                    for s in gaz.tag(toks):
                        tags[s.start] = f"B-{s.type}"
                        for j in range(s.start + 1, s.end):
                            tags[j] = f"I-{s.type}"
                out.append((words, tags, r["intent"], r.get("source", "kcc")))
        return out

    train_path = D / "intent_train_clean.jsonl"
    train = rows([train_path] if train_path.exists() else [D / "intent_train.jsonl", D / "massive_train.jsonl"])
    dev = rows([D / "intent_dev.jsonl", D / "massive_dev.jsonl"])
    test = rows([D / "intent_test.jsonl", D / "massive_test.jsonl"])
    return train, dev, test


def read_conll(path: Path):
    sents, toks, tags = [], [], []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            if toks:
                sents.append((toks, tags))
            toks, tags = [], []
            continue
        p = line.split("\t")
        if len(p) >= 2 and p[0]:
            toks.append(p[0].lower()); tags.append(p[1].strip())
    if toks:
        sents.append((toks, tags))
    return sents


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", default="joint", choices=["joint", "lid"])
    ap.add_argument("--epochs", type=float, default=2)
    ap.add_argument("--bs", type=int, default=32)
    ap.add_argument("--lr", type=float, default=4e-5)
    ap.add_argument("--max_train", type=int, default=0)
    args = ap.parse_args()
    from transformers import AutoTokenizer, get_linear_schedule_with_warmup

    torch.manual_seed(0); random.seed(0); np.random.seed(0)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(NLU_BACKBONE)
    t0 = time.time()

    if args.task == "joint":
        train, dev, test = joint_data()
        random.Random(1).shuffle(train)  # the cleaned file is grouped by source/class; shuffle before any --max_train cap
        intents = sorted({r[2] for r in train})
        tagset = sorted({t for r in train for t in r[1]} | {"O"})
        tagset = ["O"] + [t for t in tagset if t != "O"]
        out_dir = MODELS_DIR / "nlu_muril"
    else:
        tr = read_conll(RAW_DIR / "hinglid" / "train.txt")
        te = read_conll(RAW_DIR / "hinglid" / "test.txt")
        random.Random(1).shuffle(tr)
        dev_n = 1500
        train = [(w, t, "_", "hinglid") for w, t in tr[dev_n:]]
        dev = [(w, t, "_", "hinglid") for w, t in tr[:dev_n]]
        test = [(w, t, "_", "hinglid") for w, t in te]
        intents, tagset = [], ["HI", "EN"]
        out_dir = MODELS_DIR / "lid_muril"
    if args.max_train:
        train = train[: args.max_train]
    tag2id = {t: i for i, t in enumerate(tagset)}
    id2tag = {i: t for t, i in tag2id.items()}
    int2id = {t: i for i, t in enumerate(intents)}
    print(f"task={args.task} train={len(train)} dev={len(dev)} test={len(test)} intents={len(intents)} tags={len(tagset)}", flush=True)

    def prep(rows):
        ids, labs = encode(tok, [r[0] for r in rows], [r[1] for r in rows], tag2id)
        return [(i, l, int2id.get(r[2], 0)) for i, l, r in zip(ids, labs, rows)]

    trn, dvn, tst = prep(train), prep(dev), prep(test)
    model = JointModel(NLU_BACKBONE, len(intents), len(tagset)).to(device)
    opt = torch.optim.AdamW([{"params": model.enc.parameters(), "lr": args.lr},
                             {"params": [p for n, p in model.named_parameters() if not n.startswith("enc.")], "lr": args.lr * 10}],
                            weight_decay=0.01)
    steps = int(math.ceil(len(trn) / args.bs) * args.epochs)
    sched = get_linear_schedule_with_warmup(opt, int(0.06 * steps), steps)
    ce = nn.CrossEntropyLoss(label_smoothing=0.05)
    ce_tok = nn.CrossEntropyLoss(ignore_index=-100)
    step, ep = 0, 0
    model.train()
    while step < steps:
        for b in batches(trn, args.bs, True, seed=ep):
            ids, att, lab, y = collate(b, tok.pad_token_id, device)
            with torch.autocast("cuda", dtype=torch.bfloat16, enabled=device == "cuda"):
                il, tl = model(ids, att)
                loss = ce_tok(tl.float().reshape(-1, tl.size(-1)), lab.reshape(-1))
                if il is not None:
                    loss = loss + ce(il.float(), y)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step(); step += 1
            if step % 200 == 0:
                print(f"step {step}/{steps} loss={loss.item():.4f} {time.time() - t0:.0f}s", flush=True)
            if step >= steps:
                break
        ep += 1

    @torch.no_grad()
    def run(items):
        model.eval()
        ip, tp = [], []
        order = sorted(range(len(items)), key=lambda i: len(items[i][0]))
        res_i, res_t = [None] * len(items), [None] * len(items)
        for s in range(0, len(order), 128):
            idx = order[s:s + 128]
            ids, att, lab, y = collate([items[i] for i in idx], tok.pad_token_id, device)
            with torch.autocast("cuda", dtype=torch.bfloat16, enabled=device == "cuda"):
                il, tl = model(ids, att)
            tags = decode_tags(tl.float(), lab, id2tag)
            for k, i in enumerate(idx):
                res_t[i] = fix_bio(tags[k]) if args.task == "joint" else tags[k]
                if il is not None:
                    res_i[i] = intents[int(il[k].argmax())]
        model.train()
        return res_i, res_t

    from sklearn.metrics import accuracy_score, classification_report, f1_score

    metrics = {"backbone": NLU_BACKBONE, "task": args.task, "train_size": len(trn), "epochs": args.epochs,
               "train_minutes": (time.time() - t0) / 60}
    pi, pt = run(tst)
    gold_tags = [r[1][: len(p)] for r, p in zip(test, pt)]
    if args.task == "joint":
        gi = [r[2] for r in test]
        rep = classification_report(gi, pi, labels=intents, output_dict=True, zero_division=0)
        metrics["intent"] = {"accuracy": accuracy_score(gi, pi), "macro_f1": f1_score(gi, pi, labels=intents, average="macro"),
                             "per_class": {l: {k: rep[l][k] for k in ("precision", "recall", "f1-score", "support")} for l in intents}}
        kcc_idx = [i for i, r in enumerate(test) if r[3] == "kcc"]
        metrics["intent"]["kcc_only_accuracy"] = accuracy_score([gi[i] for i in kcc_idx], [pi[i] for i in kcc_idx])
        metrics["ner_silver_test"] = ner_eval(gold_tags, pt)
        gold = EVAL_DIR / "ner_gold.jsonl"
        if gold.exists():
            g = load_jsonl(gold)
            items = prep([(r["tokens"], r["tags"], "pest_disease", "gold") for r in g])
            _, gp = run(items)
            metrics["ner_gold_test"] = ner_eval([r["tags"][: len(p)] for r, p in zip(g, gp)], gp)
            metrics["ner_gold_test"]["sentences"] = len(g)
        print("intent acc", metrics["intent"]["accuracy"], "macroF1", metrics["intent"]["macro_f1"],
              "| NER F1", metrics["ner_silver_test"]["f1"], flush=True)
    else:
        flat_g = [t for s in gold_tags for t in s]
        flat_p = [t for s in pt for t in s]
        rep = classification_report(flat_g, flat_p, labels=tagset, output_dict=True, zero_division=0)
        metrics["lid"] = {"accuracy": accuracy_score(flat_g, flat_p), "macro_f1": f1_score(flat_g, flat_p, labels=tagset, average="macro"),
                          "per_class": {l: {k: rep[l][k] for k in ("precision", "recall", "f1-score", "support")} for l in tagset}}
        print("LID acc", metrics["lid"]["accuracy"], flush=True)

    # latency (batch of 1) for the website
    model.eval()
    sample = tst[:50]
    if device == "cuda":
        torch.cuda.synchronize()
    t1 = time.time()
    with torch.no_grad():
        for it in sample:
            ids, att, lab, y = collate([it], tok.pad_token_id, device)
            with torch.autocast("cuda", dtype=torch.bfloat16, enabled=device == "cuda"):
                model(ids, att)
    if device == "cuda":
        torch.cuda.synchronize()
    metrics["latency_ms_per_query"] = (time.time() - t1) / len(sample) * 1000
    out_dir.mkdir(parents=True, exist_ok=True)
    torch.save({k: v.half() for k, v in model.state_dict().items()}, out_dir / "model.pt")
    (out_dir / "labels.json").write_text(json.dumps({"intents": intents, "tags": tagset, "backbone": NLU_BACKBONE}), encoding="utf-8")
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=1), encoding="utf-8")
    print("saved", out_dir, f"{(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
