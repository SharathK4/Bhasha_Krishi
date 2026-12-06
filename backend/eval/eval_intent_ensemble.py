"""Intent: MuRIL joint model vs TF-IDF LR (cleaned) vs their probability ensemble, on the same held-out test set
(KCC test split + MASSIVE test). The ensemble weight is chosen on the DEV split, then reported once on TEST.
Also measures robustness on the Devanagari subset of the test set. Output: data/eval/results/intent_ensemble.json
"""
from __future__ import annotations

import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, f1_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.config import CACHE_DIR, EVAL_DIR, MODELS_DIR  # noqa: E402
from bhasha.nlu.nlu import _Joint  # noqa: E402
from bhasha.text.normalize import tokenize  # noqa: E402
from bhasha.text.script import dominant_script  # noqa: E402

D = CACHE_DIR / "kcc"


def load(split):
    rows = []
    for name in (f"intent_{split}.jsonl", f"massive_{split}.jsonl"):
        p = D / name
        if p.exists():
            rows += [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    return rows


def probs(rows, joint, tf, labels):
    texts = [r["text"] for r in rows]
    P_tf = tf["model"].predict_proba(tf["features"].transform(texts))
    tf_idx = [list(tf["labels"]).index(l) for l in labels]
    P_tf = P_tf[:, tf_idx]
    P_m = np.zeros((len(rows), len(labels)), dtype=np.float32)
    m_idx = [joint.intents.index(l) for l in labels]
    t0 = time.time()
    for i, t in enumerate(texts):
        words = [x.text for x in tokenize(t) if x.kind != "punct"][:60] or ["_"]
        p, _, _ = joint.predict(words)
        P_m[i] = p[m_idx]
    return P_tf, P_m, (time.time() - t0) / max(1, len(rows)) * 1000


def scores(y, P, labels):
    pred = [labels[i] for i in P.argmax(1)]
    return {"accuracy": round(accuracy_score(y, pred), 4), "macro_f1": round(f1_score(y, pred, average="macro"), 4),
            "weighted_f1": round(f1_score(y, pred, average="weighted"), 4)}


def main():
    joint = _Joint(MODELS_DIR / "nlu_muril")
    tf = pickle.load(open(MODELS_DIR / "intent_baselines" / "tfidf_lr_clean.pkl", "rb"))
    labels = [l for l in joint.intents if l in list(tf["labels"])]
    dev, test = load("dev"), load("test")
    dev = [r for r in dev if r["intent"] in labels]
    test = [r for r in test if r["intent"] in labels]
    Pd_tf, Pd_m, _ = probs(dev, joint, tf, labels)
    yd = [r["intent"] for r in dev]
    grid = []
    for w in np.round(np.arange(0, 1.01, 0.1), 2):
        s = scores(yd, w * Pd_m + (1 - w) * Pd_tf, labels)
        grid.append({"w_muril": float(w), **s})
    best = max(grid, key=lambda g: (g["macro_f1"], g["accuracy"]))
    Pt_tf, Pt_m, ms = probs(test, joint, tf, labels)
    yt = [r["intent"] for r in test]
    deva = [i for i, r in enumerate(test) if dominant_script(r["text"]) == "Deva"]
    res = {"test_size": len(test), "dev_size": len(dev), "labels": labels, "best_w_muril_on_dev": best["w_muril"], "dev_grid": grid,
           "muril_ms_per_query": round(ms, 1),
           "test": {"TF-IDF LR (cleaned)": scores(yt, Pt_tf, labels), "MuRIL joint": scores(yt, Pt_m, labels),
                    "Ensemble (dev-tuned)": scores(yt, best["w_muril"] * Pt_m + (1 - best["w_muril"]) * Pt_tf, labels)},
           "devanagari_subset": {"n": len(deva)}}
    if deva:
        yv = [yt[i] for i in deva]
        res["devanagari_subset"].update({"TF-IDF LR (cleaned)": scores(yv, Pt_tf[deva], labels), "MuRIL joint": scores(yv, Pt_m[deva], labels),
                                         "Ensemble (dev-tuned)": scores(yv, (best["w_muril"] * Pt_m + (1 - best["w_muril"]) * Pt_tf)[deva], labels)})
    out = EVAL_DIR / "results" / "intent_ensemble.json"
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    (MODELS_DIR / "nlu_muril" / "ensemble.json").write_text(json.dumps({"w_muril": best["w_muril"]}), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("best_w_muril_on_dev", "test", "devanagari_subset", "muril_ms_per_query")}, indent=1))


if __name__ == "__main__":
    main()
