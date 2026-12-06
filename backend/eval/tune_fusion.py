"""Learn the final-ranking fusion weights on a held-out DEV set, then report them once on the TEST set.

    final = a * RRF_norm + (1 - a) * cross_encoder + c * boosts

DEV = 1,000 real KCC queries drawn with a different seed from the same pool as the test set and disjoint from
it (no test query or gold answer is used for tuning). The grid search maximises DEV MRR@10; the chosen weights
are written to models/index/fusion.json (used by the production retriever) and the TEST scores of the tuned
system are appended to data/eval/results/retrieval.json.
"""
from __future__ import annotations

import json
import pickle
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_retrieval as ER  # noqa: E402
from bhasha.config import CACHE_DIR, EVAL_DIR, MODELS_DIR  # noqa: E402
from bhasha.retrieval.index import INDEX_DIR, BM25Index, DenseIndex, Embedder, rrf, sigmoid  # noqa: E402

INTENTS = ("pest_disease", "nutrient_fertilizer", "varieties_seeds", "weed_management", "cultural_practice", "govt_scheme")


def dev_queries(test_ids: set[str], n: int = 1000) -> list[dict]:
    rows = [json.loads(l) for l in open(CACHE_DIR / "kcc" / "kb_kcc.jsonl", encoding="utf-8")]
    cand = [r for r in rows if r["intent"] in INTENTS and len(r["query"].split()) >= 4 and r["script"] == "Latn"
            and r["id"] not in test_ids]
    random.Random(11).shuffle(cand)
    return [{"query": r["query"], "gold_id": r["id"], "intent": r["intent"], "crop": r["crop"]} for r in cand[:n]]


def features(qs, docs, by_id, bm, dense, emb, rer, gaz, clf):
    from bhasha.retrieval.hybrid import Hit, HybridRetriever

    texts = [q["query"] for q in qs]
    bm_r = [[i for i, _ in bm.search(q, ER.DEPTH)] for q in texts]
    qv = emb.encode(texts, "query", bs=128)
    _, I = dense.index.search(qv, ER.DEPTH)
    hyb, rrfs = [], []
    for b, d in zip(bm_r, I):
        f = rrf([b, [int(i) for i in d if i >= 0]])
        order = sorted(f, key=lambda i: -f[i])[: ER.DEPTH]
        hyb.append(order)
        rrfs.append(f)
    pairs, owner = [], []
    for qi, cand in enumerate(hyb):
        for i in cand[: ER.RERANK_TOP]:
            pairs.append((texts[qi], docs[i]["text"][:900]))
            owner.append((qi, i))
    sc = rer.model.predict(pairs, batch_size=128, show_progress_bar=False)
    ce = defaultdict(dict)
    for (qi, i), s in zip(owner, sc):
        ce[qi][i] = sigmoid(float(s))
    intents = clf["model"].predict(clf["features"].transform(texts)) if clf else [""] * len(texts)
    retr = HybridRetriever.__new__(HybridRetriever)
    feats = []
    for qi, cand in enumerate(hyb):
        crops = []
        for s in gaz.tag(texts[qi]):
            if s.type == "CROP":
                crops += [s.canonical.lower()] + ([s.meta["kcc"].lower()] if s.meta and s.meta.get("kcc") else [])
        top = cand[: ER.RERANK_TOP]
        mx = max(rrfs[qi][i] for i in top)
        rows = []
        for i in top:
            h = Hit(i, docs[i])
            HybridRetriever._boost(retr, h, str(intents[qi]), crops, "", [])
            rows.append((i, rrfs[qi][i] / mx, ce[qi][i], h.boost))
        feats.append((rows, cand[ER.RERANK_TOP:]))
    return feats


def rank(feats, a, c):
    out = []
    for rows, rest in feats:
        s = sorted(rows, key=lambda r: -(a * r[1] + (1 - a) * r[2] + c * r[3]))
        out.append([r[0] for r in s] + rest)
    return out


def main():
    t0 = time.time()
    docs = ER.eval_docs()
    ER.build_eval_index(docs)
    by_id = {d["id"]: i for i, d in enumerate(docs)}
    test = [json.loads(l) for l in open(EVAL_DIR / "retrieval_eval.jsonl", encoding="utf-8")]
    test = [q for q in test if q["gold_id"] in by_id]
    dev = [q for q in dev_queries({q["gold_id"] for q in test}) if q["gold_id"] in by_id]
    same_q = defaultdict(set)
    for i, d in enumerate(docs):
        if d["source"] == "KCC":
            same_q[ER.norm_q(d.get("meta", {}).get("query", d["title"]))].add(i)
    rel = lambda qs, lenient: [{by_id[q["gold_id"]]} | (same_q.get(ER.norm_q(q["query"]), set()) if lenient else set()) for q in qs]
    from bhasha.nlu import gazetteer as gz
    from bhasha.retrieval.hybrid import Reranker

    clf = None
    for name in ("tfidf_lr_clean.pkl", "tfidf_lr.pkl"):
        p = MODELS_DIR / "intent_baselines" / name
        if p.exists():
            clf = pickle.load(open(p, "rb"))
            break
    args = (docs, by_id, BM25Index.load(ER.EVAL_INDEX), DenseIndex.load(ER.EVAL_INDEX), Embedder.get(), Reranker.get(), gz.get(), clf)
    fd = features(dev, *args)
    print(f"dev features {len(dev)} {time.time() - t0:.0f}s", flush=True)
    grid = []
    for a in np.round(np.arange(0, 1.01, 0.1), 2):
        for c in (0.0, 0.25, 0.5, 1.0):
            m = ER.score(rank(fd, a, c), rel(dev, False))
            grid.append({"a": float(a), "c": c, **m})
    best = max(grid, key=lambda g: (g["mrr@10"], g["success@10"]))
    print("best on dev:", best, flush=True)
    ft = features(test, *args)
    rk = rank(ft, best["a"], best["c"])
    res_path = ER.OUT / "retrieval.json"
    res = json.loads(res_path.read_text(encoding="utf-8"))
    name = "Full system (tuned fusion)"
    res["methods"][name] = {"strict": ER.score(rk, rel(test, False)), "lenient": ER.score(rk, rel(test, True))}
    res["fusion"] = {"weights": {"a_rrf": best["a"], "c_boost": best["c"], "b_cross_encoder": round(1 - best["a"], 2)},
                     "dev_queries": len(dev), "dev_best": best, "grid": grid,
                     "intent_model": "TF-IDF LR (cleaned)" if clf else "none"}
    res_path.write_text(json.dumps(res, indent=1), encoding="utf-8")
    (INDEX_DIR / "fusion.json").write_text(json.dumps({"a_rrf": best["a"], "c_boost": best["c"]}), encoding="utf-8")
    m = res["methods"][name]
    print(f"TEST {name}: strict {m['strict']}  lenient S@10 {m['lenient']['success@10']}  ({(time.time() - t0) / 60:.1f} min)")


if __name__ == "__main__":
    main()
