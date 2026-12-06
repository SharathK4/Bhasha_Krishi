"""Token-level language identification for romanised Hindi-English code-mixed text.

Data: HingLID (Hinglish LID corpus; 31,755 train / 6,419 test sentences, token tags HI / EN).
Models compared (all evaluated on the official test split):
  1. char n-gram logistic regression   - context-free, one token at a time
  2. linear-chain CRF                   - char n-gram + neighbouring-token features (pycrfsuite)
  3. MuRIL fine-tuned token classifier  - see train_nlu.py --task lid (GPU)
"""
from __future__ import annotations

import json
import pickle
import random
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.config import MODELS_DIR, RAW_DIR  # noqa: E402
from bhasha.text.lid_features import sent_feats, to_crf_items  # noqa: E402

DATA = RAW_DIR / "hinglid"
OUT = MODELS_DIR / "lid"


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
            toks.append(p[0]); tags.append(p[1].strip())
    if toks:
        sents.append((toks, tags))
    return sents


def report(gold, pred, labels=("HI", "EN")):
    from sklearn.metrics import accuracy_score, precision_recall_fscore_support

    p, r, f, s = precision_recall_fscore_support(gold, pred, labels=list(labels), zero_division=0)
    return {"accuracy": accuracy_score(gold, pred), "macro_f1": float(np.mean(f)),
            "per_class": {l: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]), "support": int(s[i])}
                          for i, l in enumerate(labels)}}


def main():
    import pycrfsuite
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    train, test = read_conll(DATA / "train.txt"), read_conll(DATA / "test.txt")
    print(f"train sents={len(train)} test sents={len(test)}", flush=True)
    results = {"data": "HingLID (train/test official split)", "train_sentences": len(train), "test_sentences": len(test),
               "train_tokens": sum(len(t) for t, _ in train), "test_tokens": sum(len(t) for t, _ in test)}
    gold = [g for _, tags in test for g in tags]

    # ---- 1) char n-gram logistic regression (token only)
    rng = random.Random(0)
    tr_tok = [(w.lower(), g) for toks, tags in train for w, g in zip(toks, tags)]
    rng.shuffle(tr_tok)
    tr_tok = tr_tok[:500_000]
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 4), min_df=2, sublinear_tf=True)
    X = vec.fit_transform([w for w, _ in tr_tok])
    lr = LogisticRegression(C=4.0, max_iter=300, solver="liblinear")
    lr.fit(X, [g for _, g in tr_tok])
    pred_lr = lr.predict(vec.transform([w.lower() for toks, _ in test for w in toks]))
    results["char_ngram_lr"] = report(gold, list(pred_lr))
    print("LR", json.dumps(results["char_ngram_lr"]), f"{time.time() - t0:.0f}s", flush=True)
    with open(OUT / "lid_lr.pkl", "wb") as f:
        pickle.dump({"vec": vec, "lr": lr}, f)

    # ---- 2) CRF with context features
    trainer = pycrfsuite.Trainer(verbose=False)
    for toks, tags in train:
        trainer.append(to_crf_items(sent_feats(toks)), tags)
    trainer.set_params({"c1": 0.05, "c2": 0.01, "max_iterations": 120, "feature.possible_transitions": True})
    trainer.train(str(OUT / "lid_crf.model"))
    tagger = pycrfsuite.Tagger()
    tagger.open(str(OUT / "lid_crf.model"))
    pred_crf = [p for toks, _ in test for p in tagger.tag(to_crf_items(sent_feats(toks)))]
    results["crf"] = report(gold, pred_crf)
    print("CRF", json.dumps(results["crf"]), f"{time.time() - t0:.0f}s", flush=True)

    # error examples for the report
    errs = []
    k = 0
    for toks, tags in test:
        p = tagger.tag(to_crf_items(sent_feats(toks)))
        for w, g, q in zip(toks, tags, p):
            if g != q and len(errs) < 40:
                errs.append({"token": w, "gold": g, "pred": q, "sentence": " ".join(toks[:20])})
        k += 1
    results["crf_error_examples"] = errs
    results["minutes"] = (time.time() - t0) / 60
    (OUT / "metrics.json").write_text(json.dumps(results, indent=1, ensure_ascii=False))
    print("done", f"{results['minutes']:.1f} min")


if __name__ == "__main__":
    main()
