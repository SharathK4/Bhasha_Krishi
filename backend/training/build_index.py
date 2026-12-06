"""Build the BM25 and dense (multilingual-e5-small) indices over cache/kb/kb_docs.jsonl."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.retrieval.index import INDEX_DIR, BM25Index, DenseIndex, Embedder, load_docs  # noqa: E402


def main():
    t0 = time.time()
    docs = load_docs()
    texts = [d["text"] for d in docs]
    print("docs", len(docs), flush=True)
    bm = BM25Index().fit(texts)
    bm.save(INDEX_DIR)
    print(f"bm25 vocab={len(bm.vocab):,} nnz={bm.W.nnz:,} {time.time() - t0:.0f}s", flush=True)
    emb = Embedder.get()
    emb.model.max_seq_length = 256
    # sort by length for efficient batching, then restore order
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    vecs = emb.encode([texts[i][:1200] for i in order], "passage", bs=256)
    import numpy as np
    out = np.zeros_like(vecs)
    out[order] = vecs
    DenseIndex(out).save(INDEX_DIR)
    (INDEX_DIR / "meta.json").write_text(json.dumps({"docs": len(docs), "bm25_vocab": len(bm.vocab), "dim": int(out.shape[1]),
                                                     "minutes": (time.time() - t0) / 60}), encoding="utf-8")
    print(f"dense {out.shape} {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
