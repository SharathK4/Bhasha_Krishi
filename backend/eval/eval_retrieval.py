"""Retrieval evaluation: TF-IDF vs BM25 vs dense vs hybrid (RRF) vs hybrid + cross-encoder vs full system.

Test set
  2,000 held-out real farmer queries (data/eval/retrieval_eval.jsonl, built by training/prepare_kcc.py).
  For every query the gold passage is the answer a Kisan Call Centre expert actually gave to it.

Leakage control
  The production index stores "question + answer" for KCC passages, which would let a query match its own
  text. The evaluation index therefore stores the ANSWER ONLY for every KCC passage (other sources are
  unchanged), so a method has to match a farmer's question to an expert's answer.

Relevance
  strict   only the gold answer
  lenient  gold + any other answer KCC experts gave to the identical (normalised) question

Metrics
  Success@k (= Recall@k with one gold passage), MRR@10, nDCG@10 (binary gains), per-stage latency.

Outputs: data/eval/results/retrieval.json (+ a markdown table on stdout).
"""
from __future__ import annotations

import argparse
import json
import math
import pickle
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import regex as re

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.config import EVAL_DIR, MODELS_DIR  # noqa: E402
from bhasha.retrieval.index import (INDEX_DIR, BM25Index, DenseIndex, Embedder, bm25_tokens,  # noqa: E402
                                    load_docs, rrf, sigmoid)

EVAL_INDEX = MODELS_DIR / "index_eval"
OUT = EVAL_DIR / "results"
KS = (1, 5, 10, 50, 100)
DEPTH = 100
RERANK_TOP = 30


def norm_q(s: str) -> str:
    return " ".join(re.findall(r"[\p{L}\p{N}]+", s.lower()))


def eval_docs() -> list[dict]:
    out = []
    for d in load_docs():
        if d["source"] == "KCC":
            d = dict(d)
            d["text"] = d["body"]
        out.append(d)
    return out


def build_eval_index(docs: list[dict]):
    if (EVAL_INDEX / "dense.npy").exists() and (EVAL_INDEX / "bm25.npz").exists():
        return
    t0 = time.time()
    BM25Index().fit([d["text"] for d in docs]).save(EVAL_INDEX)
    print(f"eval bm25 built {time.time() - t0:.0f}s", flush=True)
    vecs = np.load(INDEX_DIR / "dense.npy").astype(np.float32)
    assert vecs.shape[0] == len(docs)
    kcc = [i for i, d in enumerate(docs) if d["source"] == "KCC"]
    emb = Embedder.get()
    emb.model.max_seq_length = 256
    order = sorted(kcc, key=lambda i: len(docs[i]["text"]))
    v = emb.encode([docs[i]["text"][:1200] for i in order], "passage", bs=256)
    vecs[order] = v
    DenseIndex(vecs).save(EVAL_INDEX)
    print(f"eval dense built ({len(kcc):,} KCC passages re-encoded answer-only) {time.time() - t0:.0f}s", flush=True)


# ---------------------------------------------------------------------------------------------- metrics
def score(rankings: list[list[int]], rels: list[set[int]]) -> dict:
    m = {f"success@{k}": 0.0 for k in KS}
    mrr = ndcg = 0.0
    for rank, rel in zip(rankings, rels):
        pos = next((r for r, i in enumerate(rank[:DEPTH]) if i in rel), None)
        for k in KS:
            m[f"success@{k}"] += pos is not None and pos < k
        if pos is not None and pos < 10:
            mrr += 1.0 / (pos + 1)
        dcg = sum(1.0 / math.log2(r + 2) for r, i in enumerate(rank[:10]) if i in rel)
        idcg = sum(1.0 / math.log2(r + 2) for r in range(min(10, len(rel))))
        ndcg += dcg / idcg if idcg else 0.0
    n = max(1, len(rankings))
    out = {k: round(v / n, 4) for k, v in m.items()}
    out["mrr@10"] = round(mrr / n, 4)
    out["ndcg@10"] = round(ndcg / n, 4)
    return out


# ---------------------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--latency-sample", type=int, default=200)
    args = ap.parse_args()
    t_all = time.time()
    docs = eval_docs()
    build_eval_index(docs)
    qs = [json.loads(l) for l in open(EVAL_DIR / "retrieval_eval.jsonl", encoding="utf-8")][: args.n]
    by_id = {d["id"]: i for i, d in enumerate(docs)}
    qs = [q for q in qs if q["gold_id"] in by_id]
    # lenient relevance: other answers given to the identical question
    same_q = defaultdict(set)
    for i, d in enumerate(docs):
        if d["source"] == "KCC":
            same_q[norm_q(d.get("meta", {}).get("query", d["title"]))].add(i)
    strict = [{by_id[q["gold_id"]]} for q in qs]
    lenient = [{by_id[q["gold_id"]]} | same_q.get(norm_q(q["query"]), set()) for q in qs]
    texts = [q["query"] for q in qs]
    print(f"{len(qs)} queries; {sum(len(l) > 1 for l in lenient)} have other answers to the identical question", flush=True)

    rankings, timing = {}, {}
    # ---- TF-IDF cosine (classic vector-space baseline)
    from sklearn.feature_extraction.text import TfidfVectorizer

    t0 = time.time()
    tf = TfidfVectorizer(tokenizer=bm25_tokens, lowercase=False, sublinear_tf=True, token_pattern=None, dtype=np.float32)
    X = tf.fit_transform([d["text"] for d in docs])
    Q = tf.transform(texts)
    S = (Q @ X.T).tocsr()
    rk = []
    for r in range(S.shape[0]):
        row = S.getrow(r)
        top = row.indices[np.argsort(-row.data)[:DEPTH]] if row.nnz else np.array([], dtype=int)
        rk.append([int(i) for i in top])
    rankings["TF-IDF cosine"] = rk
    timing["TF-IDF cosine"] = (time.time() - t0) / len(qs) * 1000
    del X, S
    print("tfidf done", flush=True)

    # ---- BM25
    bm = BM25Index.load(EVAL_INDEX)
    t0 = time.time()
    rankings["BM25"] = [[i for i, _ in bm.search(q, DEPTH)] for q in texts]
    timing["BM25"] = (time.time() - t0) / len(qs) * 1000
    print("bm25 done", flush=True)

    # ---- dense e5
    dense = DenseIndex.load(EVAL_INDEX)
    emb = Embedder.get()
    t0 = time.time()
    qv = emb.encode(texts, "query", bs=128)
    D, I = dense.index.search(qv, DEPTH)
    rankings["Dense (mE5-small)"] = [[int(i) for i in row if i >= 0] for row in I]
    timing["Dense (mE5-small)"] = (time.time() - t0) / len(qs) * 1000
    print("dense done", flush=True)

    # ---- hybrid RRF
    hyb = []
    for b, d in zip(rankings["BM25"], rankings["Dense (mE5-small)"]):
        f = rrf([b, d])
        hyb.append(sorted(f, key=lambda i: -f[i])[:DEPTH])
    rankings["Hybrid (RRF)"] = hyb

    # ---- hybrid + cross-encoder rerank of the top 30
    from bhasha.retrieval.hybrid import HybridRetriever, Reranker

    rer = Reranker.get()
    t0 = time.time()
    pairs, owner = [], []
    for qi, (q, cand) in enumerate(zip(texts, hyb)):
        for i in cand[:RERANK_TOP]:
            pairs.append((q, docs[i]["text"][:900]))
            owner.append((qi, i))
    sc = rer.model.predict(pairs, batch_size=128, show_progress_bar=False)
    rr = defaultdict(dict)
    for (qi, i), s in zip(owner, sc):
        rr[qi][i] = sigmoid(float(s))
    timing["+ cross-encoder"] = (time.time() - t0) / len(qs) * 1000
    rankings["Hybrid + cross-encoder"] = [sorted(rr[qi], key=lambda i: -rr[qi][i]) + cand[RERANK_TOP:]
                                          for qi, cand in enumerate(hyb)]
    print("rerank done", flush=True)

    # ---- full system: + entity / intent / consensus boosts (crop from the gazetteer, intent from the classifier)
    from bhasha.nlu import gazetteer as gz
    from bhasha.retrieval.hybrid import Hit

    gaz = gz.get()
    clf = None
    for name in ("tfidf_lr_clean.pkl", "tfidf_lr.pkl"):
        p = MODELS_DIR / "intent_baselines" / name
        if p.exists():
            with open(p, "rb") as fh:
                clf = pickle.load(fh)
            break
    intents = (clf["model"].predict(clf["features"].transform(texts)) if clf else [""] * len(texts))
    retr = HybridRetriever.__new__(HybridRetriever)  # only _boost is needed here
    full = []
    for qi, cand in enumerate(hyb):
        crops = []
        for s in gaz.tag(texts[qi]):
            if s.type == "CROP":
                crops += [s.canonical.lower()] + ([s.meta["kcc"].lower()] if s.meta and s.meta.get("kcc") else [])
        hits = []
        for i in cand[:RERANK_TOP]:
            h = Hit(i, docs[i], rrf=0.0, rerank=rr[qi][i])
            HybridRetriever._boost(retr, h, str(intents[qi]), crops, "", [])
            h.final = h.rerank + h.boost
            hits.append(h)
        hits.sort(key=lambda h: -h.final)
        full.append([h.idx for h in hits] + cand[RERANK_TOP:])
    rankings["Full system (+ entity/intent boosts)"] = full
    print("full done", flush=True)

    # ---- scores
    results = {"n_queries": len(qs), "n_docs": len(docs), "depth": DEPTH, "rerank_top": RERANK_TOP,
               "protocol": "answer-only KCC passages at evaluation time (no question-text leakage)", "methods": {}}
    for name, rk in rankings.items():
        results["methods"][name] = {"strict": score(rk, strict), "lenient": score(rk, lenient)}
    # per-intent breakdown for the full system and BM25
    per_intent = defaultdict(lambda: defaultdict(list))
    for qi, q in enumerate(qs):
        for name in ("BM25", "Dense (mE5-small)", "Full system (+ entity/intent boosts)"):
            per_intent[q["intent"]][name].append(int(any(i in strict[qi] for i in rankings[name][qi][:10])))
    results["per_intent_success@10"] = {it: {n: round(float(np.mean(v)), 4) for n, v in d.items()} | {"n": len(next(iter(d.values())))}
                                       for it, d in per_intent.items()}
    results["batch_ms_per_query"] = {k: round(v, 2) for k, v in timing.items()}

    # ---- online latency (single query, production code path) on a sample
    hr = HybridRetriever(index_dir=EVAL_INDEX, docs=docs)
    lat = defaultdict(list)
    for q in texts[: args.latency_sample]:
        r = hr.search(q, k=6)
        for k, v in r["timings"].items():
            lat[k].append(v)
    results["online_latency_ms"] = {k: {"p50": round(float(np.percentile(v, 50)), 1), "p95": round(float(np.percentile(v, 95)), 1)}
                                    for k, v in lat.items()}
    results["minutes"] = round((time.time() - t_all) / 60, 1)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "retrieval.json").write_text(json.dumps(results, indent=1), encoding="utf-8")

    print("\n| Method | S@1 | S@5 | S@10 | S@100 | MRR@10 | nDCG@10 | lenient S@10 |")
    print("|---|---|---|---|---|---|---|---|")
    for name, m in results["methods"].items():
        s, l = m["strict"], m["lenient"]
        print(f"| {name} | {s['success@1']:.3f} | {s['success@5']:.3f} | {s['success@10']:.3f} | {s['success@100']:.3f} | "
              f"{s['mrr@10']:.3f} | {s['ndcg@10']:.3f} | {l['success@10']:.3f} |")
    print(json.dumps(results["online_latency_ms"]), json.dumps(results["per_intent_success@10"], indent=0))


if __name__ == "__main__":
    main()
