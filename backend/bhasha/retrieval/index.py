"""Sparse (BM25) and dense (multilingual-e5) indices over the knowledge base.

BM25 is implemented on a scipy CSR matrix, so scoring a query is a sparse column slice + sum
(~5 ms for 165k documents) instead of the per-document Python loop of rank_bm25.
The dense index stores L2-normalised multilingual-e5-small vectors ("passage: ..." prefix) in FAISS.
"""
from __future__ import annotations

import json
import math
import pickle
import threading
from pathlib import Path

import numpy as np

from ..config import CACHE_DIR, EMBED_MODEL, MODELS_DIR, device
from ..text.normalize import words

INDEX_DIR = MODELS_DIR / "index"
DOCS_PATH = CACHE_DIR / "kb" / "kb_docs.jsonl"

_STOP = set("""a an the is are was were be been am i me my we our you your it its they them this that these those what which
who how when where why of in on at to for from by with and or not no do does did can could should would will shall may
please sir madam tell about regarding information info asking asked query farmer farmers want know need give
kya hai hain ho ka ki ke ko se me mein mai par pe aur ya bhi nahi kaise kab kitna kitni kitne bataye batao jankari
""".split())


def bm25_tokens(text: str) -> list[str]:
    return [w for w in words(text) if w not in _STOP and len(w) > 1]


class BM25Index:
    def __init__(self, k1: float = 1.2, b: float = 0.75):
        self.k1, self.b = k1, b
        self.vocab: dict[str, int] = {}
        self.W = None  # CSC (docs x terms) of BM25 term weights

    def fit(self, texts: list[str]):
        from scipy import sparse

        rows, cols, vals = [], [], []
        dl = np.zeros(len(texts), dtype=np.float32)
        for d, t in enumerate(texts):
            counts: dict[int, int] = {}
            toks = bm25_tokens(t)
            dl[d] = len(toks)
            for w in toks:
                j = self.vocab.setdefault(w, len(self.vocab))
                counts[j] = counts.get(j, 0) + 1
            rows += [d] * len(counts); cols += list(counts); vals += list(counts.values())
        tf = sparse.csr_matrix((np.array(vals, dtype=np.float32), (rows, cols)), shape=(len(texts), len(self.vocab)))
        df = np.bincount(tf.indices, minlength=len(self.vocab)).astype(np.float32)
        N = len(texts)
        idf = np.log(1.0 + (N - df + 0.5) / (df + 0.5)).astype(np.float32)
        avgdl = float(dl.mean()) or 1.0
        tf = tf.tocoo()
        denom = tf.data + self.k1 * (1 - self.b + self.b * dl[tf.row] / avgdl)
        w = idf[tf.col] * tf.data * (self.k1 + 1) / denom
        self.W = sparse.csc_matrix((w.astype(np.float32), (tf.row, tf.col)), shape=tf.shape)
        return self

    def scores(self, query: str) -> np.ndarray:
        q = [self.vocab[w] for w in set(bm25_tokens(query)) if w in self.vocab]
        if not q:
            return np.zeros(self.W.shape[0], dtype=np.float32)
        return np.asarray(self.W[:, q].sum(axis=1)).ravel()

    def search(self, query: str, k: int = 100):
        s = self.scores(query)
        k = min(k, len(s))
        top = np.argpartition(-s, k - 1)[:k]
        top = top[np.argsort(-s[top])]
        return [(int(i), float(s[i])) for i in top if s[i] > 0]

    def save(self, d: Path):
        from scipy import sparse

        d.mkdir(parents=True, exist_ok=True)
        sparse.save_npz(d / "bm25.npz", self.W)
        with open(d / "bm25_vocab.pkl", "wb") as f:
            pickle.dump({"vocab": self.vocab, "k1": self.k1, "b": self.b}, f)

    @classmethod
    def load(cls, d: Path):
        from scipy import sparse

        with open(d / "bm25_vocab.pkl", "rb") as f:
            m = pickle.load(f)
        obj = cls(m["k1"], m["b"])
        obj.vocab = m["vocab"]
        obj.W = sparse.load_npz(d / "bm25.npz").tocsc()
        return obj


class Embedder:
    """multilingual-e5-small wrapper (asymmetric 'query: ' / 'passage: ' prefixes)."""
    _inst = None
    _lock = threading.Lock()

    def __init__(self):
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(EMBED_MODEL, device=device())
        if device() == "cuda":
            self.model.half()

    @classmethod
    def get(cls):
        with cls._lock:
            if cls._inst is None:
                cls._inst = cls()
        return cls._inst

    def encode(self, texts: list[str], kind: str = "query", bs: int = 128) -> np.ndarray:
        pre = "query: " if kind == "query" else "passage: "
        v = self.model.encode([pre + t for t in texts], batch_size=bs, normalize_embeddings=True,
                              convert_to_numpy=True, show_progress_bar=len(texts) > 5000)
        return v.astype(np.float32)


class DenseIndex:
    def __init__(self, vecs: np.ndarray):
        import faiss

        self.vecs = vecs.astype(np.float32)
        self.index = faiss.IndexFlatIP(self.vecs.shape[1])
        self.index.add(self.vecs)

    def search_vec(self, qv: np.ndarray, k: int = 100):
        D, I = self.index.search(qv.reshape(1, -1).astype(np.float32), k)
        return [(int(i), float(d)) for i, d in zip(I[0], D[0]) if i >= 0]

    def save(self, d: Path):
        d.mkdir(parents=True, exist_ok=True)
        np.save(d / "dense.npy", self.vecs.astype(np.float16))

    @classmethod
    def load(cls, d: Path):
        return cls(np.load(d / "dense.npy").astype(np.float32))


def load_docs(path: Path = DOCS_PATH) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def rrf(rankings: list[list[int]], k: int = 60) -> dict[int, float]:
    """Reciprocal Rank Fusion (Cormack et al. 2009)."""
    out: dict[int, float] = {}
    for ranking in rankings:
        for r, i in enumerate(ranking):
            out[i] = out.get(i, 0.0) + 1.0 / (k + r + 1)
    return out


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))
