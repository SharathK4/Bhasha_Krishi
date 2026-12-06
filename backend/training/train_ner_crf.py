"""Linear-chain CRF baseline for agricultural NER (lexical + contextual features only, no gazetteer
lookups, so that it has to generalise from the silver-labelled KCC queries)."""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.config import CACHE_DIR, EVAL_DIR, MODELS_DIR  # noqa: E402
from bhasha.nlu.ner_metrics import evaluate  # noqa: E402

D = CACHE_DIR / "kcc"
OUT = MODELS_DIR / "ner_crf"


def feats(toks):
    out = []
    for i, w in enumerate(toks):
        lw = w.lower()
        f = {"bias": 1.0, "w=" + lw: 1.0, "shape=" + "".join("d" if c.isdigit() else "a" if c.isalpha() else c for c in lw)[:8]: 1.0,
             "digit": float(any(c.isdigit() for c in lw)), "hyph": float("-" in lw), "len": min(len(lw), 15) / 15}
        for k in (2, 3, 4):
            f[f"p{k}=" + lw[:k]] = 1.0
            f[f"s{k}=" + lw[-k:]] = 1.0
        for off in (-2, -1, 1, 2):
            j = i + off
            if 0 <= j < len(toks):
                o = toks[j].lower()
                f[f"{off}w=" + o] = 1.0
                f[f"{off}s3=" + o[-3:]] = 1.0
            else:
                f[f"{off}pad"] = 1.0
        if 0 < i:
            f["bi=" + toks[i - 1].lower() + "_" + lw] = 1.0
        out.append(f)
    return out


def load(name, limit=None, seed=0):
    rows = [json.loads(l) for l in (D / name).read_text(encoding="utf-8").splitlines() if l.strip()]
    if limit and len(rows) > limit:
        random.Random(seed).shuffle(rows)
        rows = rows[:limit]
    return rows


def main():
    import pycrfsuite

    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    train = load("ner_train.jsonl", limit=80_000)
    test = load("ner_test.jsonl")
    tr = pycrfsuite.Trainer(verbose=False)
    for r in train:
        tr.append(feats(r["tokens"]), r["tags"])
    tr.set_params({"c1": 0.05, "c2": 0.01, "max_iterations": 150, "feature.possible_transitions": True})
    tr.train(str(OUT / "ner.crfsuite"))
    tagger = pycrfsuite.Tagger()
    tagger.open(str(OUT / "ner.crfsuite"))
    pred = [tagger.tag(feats(r["tokens"])) for r in test]
    res = {"train_sentences": len(train), "silver_test": evaluate([r["tags"] for r in test], pred)}
    # subset: sentences where the gazetteer needed fuzzy matching (misspellings)
    fz = [(r, p) for r, p in zip(test, pred) if "fuzzy" in r.get("methods", [])]
    if fz:
        res["silver_test_fuzzy_subset"] = evaluate([r["tags"] for r, _ in fz], [p for _, p in fz])
        res["silver_test_fuzzy_subset"]["sentences"] = len(fz)
    gold = EVAL_DIR / "ner_gold.jsonl"
    if gold.exists():
        g = [json.loads(l) for l in gold.read_text(encoding="utf-8").splitlines() if l.strip()]
        res["gold_test"] = evaluate([r["tags"] for r in g], [tagger.tag(feats(r["tokens"])) for r in g])
        res["gold_test"]["sentences"] = len(g)
    res["minutes"] = (time.time() - t0) / 60
    (OUT / "metrics.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if kk != "per_type"}) for k, v in res.items()}, indent=1))


if __name__ == "__main__":
    main()
