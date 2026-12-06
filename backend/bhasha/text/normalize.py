"""Text pre-processing: normalisation and script-aware tokenisation.

Farmer text is noisy: ALL-CAPS call-centre notes, HTML entities, Devanagari digits,
elongated letters ("plzzzz"), mixed scripts inside one sentence, and agronomy-specific
tokens such as NPK grades (18:18:18), formulations (75% WP) and variety codes (PBW-550).
The tokenizer keeps those units intact and records character offsets so that entity spans
can always be projected back onto the user's original string.
"""
from __future__ import annotations

import html
import unicodedata
from dataclasses import dataclass

import regex as re

from .script import token_script

_ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿­"), None)
_INDIC_DIGITS = {}
for base in (0x0966, 0x09E6, 0x0A66, 0x0AE6, 0x0B66, 0x0BE6, 0x0C66, 0x0CE6, 0x0D66, 0x06F0, 0x0660):
    for i in range(10):
        _INDIC_DIGITS[base + i] = str(i)
_PUNCT_MAP = {ord("।"): ".", ord("॥"): ".", ord("‘"): "'", ord("’"): "'",
              ord("“"): '"', ord("”"): '"', ord("–"): "-", ord("—"): "-",
              ord(" "): " ", ord("₹"): " rs "}

_EMOJI = re.compile(r"[\p{Extended_Pictographic}\p{Emoji_Presentation}]+")
_ELONG = re.compile(r"(\p{Latin})\1{2,}")          # "plzzzz" -> "plzz"
_PUNCT_RUN = re.compile(r"([?!.,;:])\1+")          # "????" -> "?"
_SPACES = re.compile(r"\s+")

# Order matters: the first alternative that matches wins.
_TOKEN_RE = re.compile(r"""
    (?P<npk>\d{1,2}(?::\d{1,2}){2,3})                         # NPK grade 18:18:18 / 0:52:34
  | (?P<code>[\p{Latin}]{1,6}-?\d{2,6}(?:-\d{1,4})?[\p{Latin}]?)  # variety/product codes PBW-550, HD2967
  | (?P<num>\d+(?:[.,]\d+)*\s?%?)                             # numbers, decimals, percentages
  | (?P<word>[\p{L}\p{M}]+(?:[-'][\p{L}\p{M}]+)*)              # words incl. Indic combining marks
  | (?P<punct>[^\s\p{L}\p{M}\p{N}])                            # any single symbol
""", re.VERBOSE)


@dataclass
class Token:
    text: str
    start: int
    end: int
    kind: str      # npk | code | num | word | punct
    script: str    # Latn | Deva | Telu | ... | Zyyy

    def as_dict(self):
        return {"text": self.text, "start": self.start, "end": self.end, "kind": self.kind, "script": self.script}


def normalize(text: str, lower: bool = True, strip_emoji: bool = True) -> str:
    """Canonical form used by every downstream model (training and inference alike)."""
    if not text:
        return ""
    t = html.unescape(str(text))
    t = unicodedata.normalize("NFC", t)
    t = t.translate(_ZERO_WIDTH).translate(_INDIC_DIGITS).translate(_PUNCT_MAP)
    if strip_emoji:
        t = _EMOJI.sub(" ", t)
    t = _ELONG.sub(r"\1\1", t)
    t = _PUNCT_RUN.sub(r"\1", t)
    # "75%wp" -> "75% wp", "2gm" -> "2 gm", "500ml" -> "500 ml" (keep 18:18:18 and codes intact)
    t = re.sub(r"(?<=\d)(?=(?:ml|mls|gm|gms|g|kg|kgs|ltr|lit|l|litre|liter|qtl|q|ha|acre|wp|ec|sl|sc|wg|wdg|sg|gr|cs|od|ew)\b)", " ", t, flags=re.I)
    t = re.sub(r"(?<=%)(?=\p{L})", " ", t)
    t = _SPACES.sub(" ", t).strip()
    if lower:
        t = t.lower()
    return t


def tokenize(text: str) -> list[Token]:
    toks = []
    for m in _TOKEN_RE.finditer(text):
        kind = m.lastgroup or "word"
        s = m.group(0).strip()
        if not s:
            continue
        start = m.start() + (len(m.group(0)) - len(m.group(0).lstrip()))
        toks.append(Token(s, start, start + len(s), kind, token_script(s)))
    return toks


def words(text: str) -> list[str]:
    """Normalised word list (drops punctuation) - used by classical baselines and BM25."""
    return [t.text for t in tokenize(normalize(text)) if t.kind != "punct"]


if __name__ == "__main__":  # quick manual check
    for s in ["Mere TOMATO ke leaves pe brown spots aa rahe hain, kya spray karun??? plzzzz",
              "मेरी paddy crop में stem borer लग गया है, Cartap 4G कितना डालूं? २ एकड़ है।",
              "NPK 19:19:19 @ 5gm/litre aur PBW-550 variety; 75%WP mancozeb 2.5 g/l"]:
        n = normalize(s)
        print(n)
        print([(t.text, t.kind, t.script) for t in tokenize(n)])
