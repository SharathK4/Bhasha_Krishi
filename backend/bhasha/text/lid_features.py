"""CRF features for token-level LID (shared by training/train_lid.py and bhasha/text/lid.py)."""
from __future__ import annotations


def shape(w: str) -> str:
    s = "".join("X" if c.isupper() else "x" if c.islower() else "d" if c.isdigit() else c for c in w)
    out = []
    for c in s:
        if not out or out[-1] != c:
            out.append(c)
    return "".join(out)[:6]


def tok_feats(w: str, prefix: str) -> dict:
    lw = w.lower()
    f = {f"{prefix}w": lw, f"{prefix}shape": shape(w), f"{prefix}len": min(len(w), 12),
         f"{prefix}digit": lw.isdigit()}
    for k in (1, 2, 3, 4):
        f[f"{prefix}pre{k}"] = lw[:k]
        f[f"{prefix}suf{k}"] = lw[-k:]
    f[f"{prefix}aa"] = "aa" in lw or "ee" in lw or "oo" in lw
    f[f"{prefix}endvowel"] = lw[-1:] in "aeiou"
    return f


def sent_feats(toks):
    feats = []
    for i, w in enumerate(toks):
        f = {"bias": 1.0}
        f.update(tok_feats(w, ""))
        for off in (-2, -1, 1, 2):
            j = i + off
            if 0 <= j < len(toks):
                lw = toks[j].lower()
                f[f"{off}:w"] = lw
                f[f"{off}:suf3"] = lw[-3:]
                f[f"{off}:suf2"] = lw[-2:]
            else:
                f[f"{off}:pad"] = True
        feats.append({k: (str(v) if not isinstance(v, (int, float, bool)) else v) for k, v in f.items()})
    return feats


def to_crf_items(feats):
    items = []
    for f in feats:
        d = {}
        for k, v in f.items():
            if isinstance(v, bool):
                d[k] = 1.0 if v else 0.0
            elif isinstance(v, (int, float)) and k != "len":
                d[k] = float(v)
            else:
                d[f"{k}={v}"] = 1.0
        items.append(d)
    return items


def crf_items(words: list[str]):
    return to_crf_items(sent_feats(words))
