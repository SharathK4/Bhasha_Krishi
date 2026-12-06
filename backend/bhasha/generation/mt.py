"""Translate-test for Indic languages beyond Hindi (NLLB-200 distilled 600M).

Hindi, English and Hinglish are handled natively (MuRIL NLU + Qwen generation). For Marathi, Bengali, Tamil,
Telugu, Gujarati, Kannada, Malayalam, Punjabi, Odia and Urdu the question is translated to English for NLU and
retrieval, the grounded answer is generated in English, and each verified bullet is translated back.
Citation markers are re-attached after translation, and a translated line whose numbers differ from the English
one is kept in English, so translation can never alter a dose, price or date.
"""
from __future__ import annotations

import threading
import time

import regex as re

from ..config import MT_MODEL, device
from ..text.normalize import _INDIC_DIGITS

NLLB = {"en": "eng_Latn", "hi": "hin_Deva", "mr": "mar_Deva", "bn": "ben_Beng", "ta": "tam_Taml", "te": "tel_Telu",
        "gu": "guj_Gujr", "kn": "kan_Knda", "ml": "mal_Mlym", "pa": "pan_Guru", "or": "ory_Orya", "ur": "urd_Arab",
        "as": "asm_Beng", "ne": "npi_Deva"}
LANG_NAME = {"en": "English", "hi": "Hindi", "mr": "Marathi", "bn": "Bengali", "ta": "Tamil", "te": "Telugu",
             "gu": "Gujarati", "kn": "Kannada", "ml": "Malayalam", "pa": "Punjabi", "or": "Odia", "ur": "Urdu",
             "as": "Assamese", "ne": "Nepali"}
_CITE = re.compile(r"\s*\[\d+\]")
_NUM = re.compile(r"\d+(?:[.,]\d+)*")
_LETTERS = re.compile(r"\p{L}{2,}")
_MARATHI = re.compile(r"(?:आहे|आहेत|आणि|च्या|मध्ये|माझ्या|माझे|माझी|काय|कसे|करावे|झाला|झाली|नाही|पिकावर|शेतात)")


def refine_devanagari(text: str) -> str:
    """Marathi and Hindi share Devanagari; a few frequent Marathi function words separate them."""
    return "mr" if len(_MARATHI.findall(text)) >= 1 else "hi"


class Translator:
    def __init__(self):
        import torch
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        t0 = time.time()
        self.dev = device()
        self.tok = AutoTokenizer.from_pretrained(MT_MODEL)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(
            MT_MODEL, dtype=torch.float16 if self.dev == "cuda" else torch.float32).to(self.dev).eval()
        self.lock = threading.Lock()
        self.load_seconds = round(time.time() - t0, 1)

    def _run(self, texts: list[str], src: str, tgt: str, max_len: int) -> list[str]:
        import torch

        self.tok.src_lang = NLLB[src]
        with self.lock, torch.inference_mode():
            enc = self.tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=max_len).to(self.dev)
            out = self.model.generate(**enc, forced_bos_token_id=self.tok.convert_tokens_to_ids(NLLB[tgt]),
                                      max_new_tokens=max_len, num_beams=3)
        return self.tok.batch_decode(out, skip_special_tokens=True)

    def translate(self, texts: list[str], src: str, tgt: str, max_len: int = 256) -> list[str]:
        """Questions into English as they are. Answers out of English line by line, with two guarantees:
        citation markers are taken off before and put back after (NLLB garbles them), and a translated line
        must carry exactly the numbers of the English line (doses, prices, dates); if it does not, the
        English line is kept, because a wrong dose is worse than a line in English."""
        if not texts or src == tgt:
            return texts
        if tgt == "en":
            return self._run(texts, src, tgt, max_len)
        bodies, cites = [], []
        for t in texts:
            cites.append("".join(_CITE.findall(t)))
            bodies.append(_CITE.sub("", t).strip())
        todo = [i for i, b in enumerate(bodies) if _LETTERS.search(b)]
        res = list(bodies)
        for i, r in zip(todo, self._run([bodies[i] for i in todo], src, tgt, max_len) if todo else []):
            res[i] = r if _numbers(r) == _numbers(bodies[i]) else bodies[i]
        return [(r.rstrip() + " " + c) if c else r.rstrip() for r, c in zip(res, cites)]


def _numbers(text: str) -> list[str]:
    return sorted(n.replace(",", "") for n in _NUM.findall(text.translate(_INDIC_DIGITS)))


_T: Translator | None = None
_TL = threading.Lock()


def get() -> Translator | None:
    global _T
    with _TL:
        if _T is None:
            try:
                _T = Translator()
            except Exception as e:  # pragma: no cover
                print("NLLB unavailable:", e)
                return None
    return _T
