"""Unicode script identification for Indian-language text.

Every token is tagged with the writing system it is typed in. Script is the first and
cheapest signal for language identification: Telugu/Tamil/Kannada/... scripts map almost
one-to-one to a language, while Latin and Devanagari need a statistical model
(Latin -> English vs romanised Hindi, Devanagari -> Hindi vs Marathi).
"""
from __future__ import annotations

from collections import Counter

# (start, end, script)
_RANGES = [
    (0x0900, 0x097F, "Deva"), (0xA8E0, 0xA8FF, "Deva"),
    (0x0980, 0x09FF, "Beng"), (0x0A00, 0x0A7F, "Guru"), (0x0A80, 0x0AFF, "Gujr"),
    (0x0B00, 0x0B7F, "Orya"), (0x0B80, 0x0BFF, "Taml"), (0x0C00, 0x0C7F, "Telu"),
    (0x0C80, 0x0CFF, "Knda"), (0x0D00, 0x0D7F, "Mlym"),
    (0x0600, 0x06FF, "Arab"), (0x0750, 0x077F, "Arab"), (0xFB50, 0xFDFF, "Arab"), (0xFE70, 0xFEFF, "Arab"),
    (0x0041, 0x005A, "Latn"), (0x0061, 0x007A, "Latn"), (0x00C0, 0x024F, "Latn"),
]

SCRIPT_TO_LANG = {
    "Beng": "bn", "Guru": "pa", "Gujr": "gu", "Orya": "or", "Taml": "ta",
    "Telu": "te", "Knda": "kn", "Mlym": "ml", "Arab": "ur",
}

LANG_NAMES = {
    "en": "English", "hi": "Hindi", "hi-Latn": "Hinglish (romanised Hindi)", "mr": "Marathi", "bn": "Bengali",
    "pa": "Punjabi", "gu": "Gujarati", "or": "Odia", "ta": "Tamil", "te": "Telugu", "kn": "Kannada",
    "ml": "Malayalam", "ur": "Urdu",
}

# NLLB-200 language codes used by the translation layer
NLLB_CODES = {
    "en": "eng_Latn", "hi": "hin_Deva", "mr": "mar_Deva", "bn": "ben_Beng", "pa": "pan_Guru",
    "gu": "guj_Gujr", "or": "ory_Orya", "ta": "tam_Taml", "te": "tel_Telu", "kn": "kan_Knda",
    "ml": "mal_Mlym", "ur": "urd_Arab",
}


def char_script(ch: str) -> str | None:
    cp = ord(ch)
    for lo, hi, name in _RANGES:
        if lo <= cp <= hi:
            return name
    return None


def token_script(tok: str) -> str:
    """Majority script of the letters in a token; digits -> 'Zyyy' (common)."""
    counts = Counter(s for s in (char_script(c) for c in tok) if s)
    if not counts:
        return "Zyyy"
    return counts.most_common(1)[0][0]


def script_profile(text: str) -> dict[str, float]:
    counts = Counter(s for s in (char_script(c) for c in text) if s)
    total = sum(counts.values()) or 1
    return {k: v / total for k, v in counts.most_common()}


def dominant_script(text: str) -> str:
    prof = script_profile(text)
    return next(iter(prof), "Zyyy")


def is_script_mixed(text: str, min_share: float = 0.15) -> bool:
    prof = script_profile(text)
    return sum(1 for v in prof.values() if v >= min_share) > 1
