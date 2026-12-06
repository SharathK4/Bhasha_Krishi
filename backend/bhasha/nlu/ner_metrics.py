"""Entity-level (exact span + type) precision / recall / F1 from BIO sequences, CoNLL style."""
from __future__ import annotations

from collections import Counter


def spans(tags: list[str]) -> set[tuple[int, int, str]]:
    out, start, typ = set(), None, None
    for i, t in enumerate(list(tags) + ["O"]):
        if t.startswith("B-") or t == "O" or (t.startswith("I-") and t[2:] != typ):
            if start is not None:
                out.add((start, i, typ))
            start, typ = (i, t[2:]) if t.startswith(("B-", "I-")) else (None, None)
    return out


def evaluate(gold_seqs, pred_seqs) -> dict:
    tp, fp, fn = Counter(), Counter(), Counter()
    for g, p in zip(gold_seqs, pred_seqs):
        gs, ps = spans(g), spans(p)
        for s in ps & gs:
            tp[s[2]] += 1
        for s in ps - gs:
            fp[s[2]] += 1
        for s in gs - ps:
            fn[s[2]] += 1
    types = sorted(set(tp) | set(fp) | set(fn))

    def prf(a, b, c):
        p = a / (a + b) if a + b else 0.0
        r = a / (a + c) if a + c else 0.0
        return p, r, (2 * p * r / (p + r) if p + r else 0.0)

    per = {}
    for t in types:
        p, r, f = prf(tp[t], fp[t], fn[t])
        per[t] = {"precision": p, "recall": r, "f1": f, "support": tp[t] + fn[t]}
    P, R, F = prf(sum(tp.values()), sum(fp.values()), sum(fn.values()))
    macro = sum(v["f1"] for v in per.values()) / len(per) if per else 0.0
    return {"precision": P, "recall": R, "f1": F, "macro_f1": macro, "per_type": per}
