"""Hybrid retrieval: BM25 + dense e5 -> Reciprocal Rank Fusion -> cross-encoder rerank -> entity/intent
boosts -> sentence-level context compression.

Every stage's scores are kept on the hit so the website can draw the retrieval funnel.
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path
import time
from dataclasses import dataclass, field

import numpy as np

from ..config import RERANK_MODEL, device
from .index import INDEX_DIR, BM25Index, DenseIndex, Embedder, load_docs, rrf, sigmoid

# KCC answers that are really a (now stale) weather forecast, e.g. "bunda bandi ki sambhavna hai"
_STALE_WEATHER = re.compile(r"(?:bunda\s*bandi|boonda\s*baandi|b[a]+rish\s+ki\s+sambhavna|varsha\s+ki\s+sambhavna|weather\s+forecast|"
                            r"chance\s+of\s+rain|rain(?:fall)?\s+(?:is\s+)?(?:expected|likely)|mausam\s+(?:saaf|kharab)\s+rahega|"
                            r"बूंदाबांदी|बारिश\s+की\s+संभावना|वर्षा\s+की\s+संभावना)", re.I)

SOURCE_PRIOR = {
    "govt_scheme": {"Scheme card": 0.25, "myScheme": 0.12, "KCC": -0.05},
    "market_price": {"MSP": 0.3},
    "pest_disease": {"KCC": 0.03, "PlantVillage": 0.02},
}


@dataclass
class Hit:
    idx: int
    doc: dict
    bm25_rank: int | None = None
    dense_rank: int | None = None
    rrf: float = 0.0
    rerank: float = 0.0
    boost: float = 0.0
    penalty: float = 0.0
    final: float = 0.0
    reasons: list = field(default_factory=list)

    def as_dict(self, body_chars: int = 600):
        d = self.doc
        return {"id": d["id"], "source": d["source"], "title": d["title"][:160], "body": d["body"][:body_chars],
                "url": d.get("url", ""), "crop": d.get("crop", ""), "state": d.get("state", ""), "year": d.get("year"),
                "bm25_rank": self.bm25_rank, "dense_rank": self.dense_rank, "rrf": round(self.rrf, 4),
                "rerank": round(self.rerank, 4), "boost": round(self.boost, 3), "penalty": round(self.penalty, 3), "final": round(self.final, 4),
                "reasons": self.reasons, "meta": {k: v for k, v in d.get("meta", {}).items() if k in
                                                  ("support", "district", "level", "image", "image_credit", "image_license",
                                                   "category", "pathogen", "sources", "as_of")}}


class Reranker:
    _inst = None
    _lock = threading.Lock()

    def __init__(self):
        from sentence_transformers import CrossEncoder

        self.model = CrossEncoder(RERANK_MODEL, device=device(), max_length=320)
        if device() == "cuda":
            self.model.model.half()

    @classmethod
    def get(cls):
        with cls._lock:
            if cls._inst is None:
                cls._inst = cls()
        return cls._inst

    def score(self, query: str, passages: list[str]) -> np.ndarray:
        if not passages:
            return np.zeros(0)
        return np.asarray(self.model.predict([(query, p) for p in passages], batch_size=32, show_progress_bar=False),
                          dtype=np.float32)


class HybridRetriever:
    def __init__(self, index_dir=INDEX_DIR, docs: list[dict] | None = None, use_reranker: bool = True):
        t0 = time.time()
        self.docs = docs or load_docs()
        self.bm25 = BM25Index.load(index_dir)
        self.dense = DenseIndex.load(index_dir)
        assert self.dense.vecs.shape[0] == len(self.docs), "index and documents are out of sync - rebuild the index"
        self.embedder = Embedder.get()
        self.reranker = Reranker.get() if use_reranker else None
        self.by_id = {d["id"]: i for i, d in enumerate(self.docs)}
        # final = a * RRF_norm + (1 - a) * cross-encoder + c * boosts ; weights learned on a dev set (eval/tune_fusion.py)
        fw = Path(index_dir) / "fusion.json"
        self.fusion = json.loads(fw.read_text()) if fw.exists() else {"a_rrf": 0.5, "c_boost": 0.5}
        self.load_seconds = time.time() - t0

    # ------------------------------------------------------------------
    def search(self, query: str, k: int = 6, intent: str = "", crops: list[str] | None = None, state: str = "",
               sources: set[str] | None = None, banned_terms: list[str] | None = None, depth: int = 100,
               rerank_top: int = 30, mode: str = "hybrid+rerank") -> dict:
        t = {}
        t0 = time.time()
        crops = [c.lower() for c in (crops or []) if c]
        bm = self.bm25.search(query, depth) if mode != "dense" else []
        t["bm25_ms"] = (time.time() - t0) * 1000
        t1 = time.time()
        qv = self.embedder.encode([query], "query")[0]
        dn = self.dense.search_vec(qv, depth) if mode != "bm25" else []
        t["dense_ms"] = (time.time() - t1) * 1000
        bm_rank = {i: r for r, (i, _) in enumerate(bm)}
        dn_rank = {i: r for r, (i, _) in enumerate(dn)}
        fused = rrf([[i for i, _ in bm], [i for i, _ in dn]])
        cand = sorted(fused, key=lambda i: -fused[i])
        if sources:
            cand = [i for i in cand if self.docs[i]["source"] in sources]
        hits = [Hit(i, self.docs[i], bm_rank.get(i), dn_rank.get(i), fused[i]) for i in cand[: max(rerank_top, k)]]
        t2 = time.time()
        mx = max(h.rrf for h in hits) if hits else 1.0
        a, c = self.fusion["a_rrf"], self.fusion["c_boost"]
        if self.reranker is not None and "rerank" in mode and hits:
            sc = self.reranker.score(query, [h.doc["text"][:900] for h in hits])
            for h, s in zip(hits, sc):
                h.rerank = sigmoid(float(s))
        else:
            a = 1.0
            for h in hits:
                h.rerank = h.rrf / mx
        t["rerank_ms"] = (time.time() - t2) * 1000
        for h in hits:
            self._boost(h, intent, crops, state, banned_terms or [])
            # penalties (banned pesticide, another state's scheme) always apply at full strength
            h.final = a * h.rrf / mx + (1 - a) * h.rerank + c * h.boost + h.penalty
        hits.sort(key=lambda h: -h.final)
        # de-duplicate near-identical answers (same first 120 normalised chars)
        seen, out = set(), []
        for h in hits:
            key = re.sub(r"\W+", "", h.doc["body"].lower())[:120]
            if key in seen:
                continue
            seen.add(key)
            out.append(h)
            if len(out) >= k:
                break
        t["total_ms"] = (time.time() - t0) * 1000
        return {"hits": out, "timings": {k2: round(v, 1) for k2, v in t.items()}, "n_bm25": len(bm), "n_dense": len(dn),
                "n_fused": len(fused), "n_reranked": len(hits)}

    def _boost(self, h: Hit, intent: str, crops: list[str], state: str, banned_terms: list[str]):
        d = h.doc
        b = 0.0
        prior = SOURCE_PRIOR.get(intent, {}).get(d["source"], 0.0)
        if prior:
            b += prior; h.reasons.append(f"source:{d['source']}{prior:+.2f}")
        dc = (d.get("crop") or "").lower()
        if crops and dc:
            if any(c in dc or dc.split(" (")[0] in c for c in crops):
                b += 0.15; h.reasons.append("crop match +0.15")
            elif d["source"] == "KCC":
                b -= 0.12; h.reasons.append("other crop -0.12")
        if intent and d.get("intent") == intent:
            b += 0.04; h.reasons.append("intent match +0.04")
        ds = (d.get("state") or "").lower()
        if state and ds and d["source"] in ("myScheme", "Scheme card"):
            if state.lower() in ds or ds in state.lower():
                b += 0.2; h.reasons.append("state scheme +0.20")
            else:
                h.penalty -= 0.2; h.reasons.append("other state -0.20")
        sup = d.get("meta", {}).get("support", 0) or 0
        if sup > 1:
            b += min(0.06, 0.015 * np.log1p(sup)); h.reasons.append(f"consensus x{sup}")
        yr = d.get("year") or 0
        if d["source"] == "KCC" and yr:
            b += 0.01 * max(0, min(yr, 2025) - 2018) / 7 * 3
        if d["source"] == "KCC" and intent != "weather" and _STALE_WEATHER.search(d["body"]):
            h.penalty -= 0.3; h.reasons.append("stale weather answer -0.30")
        if banned_terms:
            low = d["body"].lower()
            if any(t in low for t in banned_terms):
                h.penalty -= 0.5; h.reasons.append("mentions banned pesticide -0.50")
        h.boost = b


# ---------------------------------------------------------------------- context compression
_SENT = re.compile(r"(?<=[.!?।|])\s+|\n+")


def compress(query: str, hits: list[Hit], budget_chars: int = 2200, per_doc: int = 3) -> list[dict]:
    """Keep the sentences of the top passages that are most similar to the query (e5 cosine)."""
    emb = Embedder.get()
    qv = emb.encode([query], "query")[0]
    out, used = [], 0
    for rank, h in enumerate(hits):
        sents = [s.strip() for s in _SENT.split(h.doc["body"]) if len(s.strip()) > 12] or [h.doc["body"][:400]]
        if len(sents) > per_doc:
            sv = emb.encode(sents[:40], "passage")
            order = np.argsort(-(sv @ qv))[:per_doc]
            keep = [sents[i] for i in sorted(order)]
        else:
            keep = sents
        text = " ".join(keep)[:900]
        if used + len(text) > budget_chars and out:
            break
        used += len(text)
        out.append({"ref": rank + 1, "id": h.doc["id"], "source": h.doc["source"], "title": h.doc["title"][:140],
                    "text": text, "url": h.doc.get("url", ""), "year": h.doc.get("year"),
                    "support": h.doc.get("meta", {}).get("support", 0), "orig_chars": len(h.doc["body"]), "kept_chars": len(text)})
    return out


_R: HybridRetriever | None = None
_RL = threading.Lock()


def get() -> HybridRetriever:
    global _R
    with _RL:
        if _R is None:
            _R = HybridRetriever()
    return _R
