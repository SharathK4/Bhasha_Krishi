"""Roman <-> Devanagari transliteration.

Two systems are provided so the report can compare them:
  * ``rule_romanize``  - a deterministic Hunterian-style romaniser with schwa deletion (baseline)
  * ``Transliterator`` - a character-level Transformer trained on Google's Dakshina v1.0 Hindi
                          lexicon + aligned romanised Wikipedia text (training/train_translit.py)

The pipeline uses word-level transliteration, so token boundaries (and therefore entity spans)
stay aligned between the user's original text and the script-unified text.
"""
from __future__ import annotations

import json
import math
import threading
from functools import lru_cache

from ..config import MODELS_DIR

PAD, BOS, EOS, UNK, TO_DEV, TO_LAT = 0, 1, 2, 3, 4, 5

# --------------------------------------------------------------------------- rule-based baseline
_CONS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
    "ष": "sh", "स": "s", "ह": "h", "ळ": "l", "क़": "q", "ख़": "kh", "ग़": "g", "ज़": "z", "ड़": "r", "ढ़": "rh",
    "फ़": "f", "य़": "y",
}
_NUKTA_BASE = {"क": "क़", "ख": "ख़", "ग": "ग़", "ज": "ज़", "ड": "ड़", "ढ": "ढ़", "फ": "फ़", "य": "य़"}
_VOW = {"अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo", "ऋ": "ri", "ए": "e", "ऐ": "ai",
        "ओ": "o", "औ": "au", "ऑ": "o", "ऍ": "e"}
_MATRA = {"ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "ृ": "ri", "े": "e", "ै": "ai", "ो": "o",
          "ौ": "au", "ॉ": "o", "ॅ": "e"}
_SIGNS = {"ं": "n", "ँ": "n", "ः": "h"}
_VIRAMA, _NUKTA = "्", "़"


def rule_romanize(word: str) -> str:
    """Deterministic romanisation with word-final and simple medial schwa deletion."""
    units = []  # (roman_consonant_or_vowel, kind) kind: C (consonant w/ inherent a), V, M (matra), S
    chars = list(word)
    i = 0
    while i < len(chars):
        ch = chars[i]
        if i + 1 < len(chars) and chars[i + 1] == _NUKTA and ch in _NUKTA_BASE:
            ch = _NUKTA_BASE[ch]; i += 1
        if ch in _CONS:
            units.append([_CONS[ch], "C"])
        elif ch in _VOW:
            units.append([_VOW[ch], "V"])
        elif ch in _MATRA:
            if units and units[-1][1] == "C":
                units[-1][1] = "CM"
            units.append([_MATRA[ch], "M"])
        elif ch == _VIRAMA:
            if units and units[-1][1] == "C":
                units[-1][1] = "CH"  # halant: no inherent vowel
        elif ch in _SIGNS:
            units.append([_SIGNS[ch], "S"])
        elif ch == _NUKTA:
            pass
        else:
            units.append([ch, "S"])
        i += 1
    # schwa: consonants of kind C carry an inherent 'a' except word-finally and in V C_ C V contexts
    out = []
    n = len(units)
    for k, (r, kind) in enumerate(units):
        out.append(r)
        if kind == "C":
            last = all(u[1] in ("S",) for u in units[k + 1:])
            if last and k > 0:
                continue
            # medial schwa deletion: (V|M) C [C] (M|V) -> drop the 'a' of C when next is a consonant followed by a vowel
            if 0 < k < n - 2 and units[k - 1][1] in ("M", "V", "CM") and units[k + 1][1] in ("C", "CM") and \
                    units[k + 2][1] in ("M",):
                continue
            out.append("a")
    return "".join(out)


# --------------------------------------------------------------------------- neural model
class _Model:
    """Same architecture as training/train_translit.py (weights are loaded from its checkpoint)."""

    def __new__(cls, vocab_size, d=256, heads=4, layers=3, ff=1024, drop=0.1):
        import torch
        import torch.nn as nn

        class PosEnc(nn.Module):
            def __init__(self, d, maxlen=64):
                super().__init__()
                pe = torch.zeros(maxlen, d)
                pos = torch.arange(maxlen).unsqueeze(1)
                div = torch.exp(torch.arange(0, d, 2) * (-math.log(10000.0) / d))
                pe[:, 0::2] = torch.sin(pos * div)
                pe[:, 1::2] = torch.cos(pos * div)
                self.register_buffer("pe", pe.unsqueeze(0))

            def forward(self, x):
                return x + self.pe[:, : x.size(1)]

        class Translit(nn.Module):
            def __init__(self):
                super().__init__()
                self.emb = nn.Embedding(vocab_size, d, padding_idx=PAD)
                self.pos = PosEnc(d)
                self.tf = nn.Transformer(d, heads, layers, layers, ff, drop, batch_first=True, norm_first=True)
                self.out = nn.Linear(d, vocab_size)
                self.d = d

            def encode(self, src):
                return self.tf.encoder(self.pos(self.emb(src) * math.sqrt(self.d)), src_key_padding_mask=src == PAD)

            def decode(self, mem, src, tgt):
                T = tgt.size(1)
                causal = torch.triu(torch.full((T, T), float("-inf"), device=tgt.device), 1)
                h = self.tf.decoder(self.pos(self.emb(tgt) * math.sqrt(self.d)), mem, tgt_mask=causal,
                                    tgt_key_padding_mask=tgt == PAD, memory_key_padding_mask=src == PAD)
                return self.out(h)

        return Translit()


class Transliterator:
    def __init__(self, model_dir=MODELS_DIR / "translit_hi", device: str = "cpu"):
        import torch

        self.ok = (model_dir / "model.pt").exists()
        self.device = device
        self.lock = threading.Lock()
        if not self.ok:
            return
        self.itos = json.loads((model_dir / "vocab.json").read_text(encoding="utf-8"))
        self.stoi = {c: i for i, c in enumerate(self.itos)}
        self.model = _Model(len(self.itos))
        self.model.load_state_dict(torch.load(model_dir / "model.pt", map_location=device))
        self.model.to(device).eval()

    def _enc(self, s):
        return [self.stoi.get(c, UNK) for c in s]

    def _dec(self, ids):
        return "".join(self.itos[i] for i in ids if i > 5)

    def batch(self, words: list[str], direction: str, maxlen: int = 34) -> list[str]:
        """Greedy batched decoding. direction: 'lat' (Devanagari->Roman) or 'dev' (Roman->Devanagari)."""
        import torch

        if not self.ok or not words:
            return [rule_romanize(w) if direction == "lat" else w for w in words]
        tag = TO_LAT if direction == "lat" else TO_DEV
        seqs = [[tag] + self._enc(w[:32]) + [EOS] for w in words]
        L = max(map(len, seqs))
        with self.lock, torch.inference_mode():
            src = torch.tensor([s + [PAD] * (L - len(s)) for s in seqs], device=self.device)
            mem = self.model.encode(src)
            ys = torch.full((len(words), 1), BOS, dtype=torch.long, device=self.device)
            done = torch.zeros(len(words), dtype=torch.bool, device=self.device)
            for _ in range(maxlen):
                nxt = self.model.decode(mem, src, ys)[:, -1].argmax(-1)
                nxt = torch.where(done, torch.full_like(nxt, PAD), nxt)
                ys = torch.cat([ys, nxt[:, None]], 1)
                done |= nxt == EOS
                if bool(done.all()):
                    break
        out = []
        for row in ys.tolist():
            ids = []
            for t in row[1:]:
                if t in (EOS, PAD):
                    break
                ids.append(t)
            out.append(self._dec(ids))
        return out


_T: Transliterator | None = None


def get() -> Transliterator:
    global _T
    if _T is None:
        _T = Transliterator()
    return _T


@lru_cache(maxsize=50_000)
def to_roman(word: str) -> str:
    return get().batch([word], "lat")[0] or rule_romanize(word)


@lru_cache(maxsize=50_000)
def to_devanagari(word: str) -> str:
    return get().batch([word], "dev")[0] or word


_ROMAN_CACHE: dict[str, str] = {}


def romanize_tokens(tokens: list[str], scripts: list[str]) -> list[str]:
    """Transliterate every Devanagari token to Roman in one batch; other tokens pass through."""
    out = list(tokens)
    todo = sorted({tokens[i] for i, s in enumerate(scripts) if s == "Deva" and tokens[i] not in _ROMAN_CACHE})
    if todo:
        for w, r in zip(todo, get().batch(todo, "lat")):
            _ROMAN_CACHE[w] = r or rule_romanize(w)
    for i, s in enumerate(scripts):
        if s == "Deva":
            out[i] = _ROMAN_CACHE[tokens[i]]
    return out
