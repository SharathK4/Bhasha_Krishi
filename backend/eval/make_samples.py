"""Copy a handful of REAL held-out test images (never seen in training) into data/samples/ for the Crop Doctor demo.

Images come from the official PlantVillage colour test split (Hughes & Salathe 2015; hf: mohanty/PlantVillage) and
the held-out split of the Indian rice-leaf dataset (hf: Project-AgML/rice_leaf_disease_classification_india).
"""
from __future__ import annotations

import json
import random
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.config import DATA_DIR, KB_DIR, RAW_DIR  # noqa: E402

PV_ROOT = RAW_DIR / "plantvillage"
RICE_SPLIT = RAW_DIR / "rice_india" / "images" / "split.json"
WANT = ["Tomato___Late_blight", "Potato___Early_blight", "Apple___Apple_scab", "Corn_(maize)___Common_rust_",
        "Grape___Black_rot", "Rice___Leaf_blast", "Rice___Brown_spot", "Pepper,_bell___Bacterial_spot",
        "Tomato___Tomato_Yellow_Leaf_Curl_Virus", "Tomato___healthy", "Strawberry___Leaf_scorch", "Rice___Bacterial_leaf_blight"]


def main():
    out = DATA_DIR / "samples"
    out.mkdir(parents=True, exist_ok=True)
    info = json.loads((KB_DIR / "disease_classes.json").read_text(encoding="utf-8"))
    test = []
    for line in (PV_ROOT / "splits" / "color_test.txt").read_text(encoding="utf-8").splitlines():
        if line.strip():
            test.append((str(PV_ROOT / line.strip()), line.strip().split("/")[2], "PlantVillage (test split)"))
    if RICE_SPLIT.exists():
        test += [(p, c, "Indian rice leaf dataset (held-out split)") for p, c in json.loads(RICE_SPLIT.read_text())["test"]]
    rng = random.Random(7)
    meta = []
    for cls in WANT:
        cand = [t for t in test if t[1] == cls and Path(t[0]).exists()]
        if not cand:
            print("missing", cls)
            continue
        src, c, origin = rng.choice(cand)
        name = f"{len(meta) + 1:02d}_{c.split('___')[0].split(',')[0].split('_(')[0].lower()}{Path(src).suffix.lower() or '.jpg'}"
        shutil.copy(src, out / name)
        i = info.get(c, {})
        meta.append({"file": name, "url": f"/samples/{name}", "true_class": c, "crop": i.get("crop", ""),
                     "disease": i.get("disease", ""), "healthy": i.get("healthy", False), "origin": origin})
    (out / "samples.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(len(meta), "samples ->", out)


if __name__ == "__main__":
    main()
