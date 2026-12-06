"""Token- and sentence-level language identification for code-mixed farmer text.

* Native-script tokens are labelled by Unicode script (Devanagari -> hi, Tamil -> ta, ...).
* Romanised tokens are labelled HI/EN by a CRF trained on HingLID (training/train_lid.py),
  falling back to the character n-gram logistic-regression model.
* Numbers, punctuation, NPK grades and product codes are language-independent ("UNIV").

The sentence decision drives the reply language, and the Code-Mixing Index (Das & Gambaeck 2014)
is reported in the pipeline trace: CMI = 100 * (1 - max_lang_tokens / (n - univ_tokens)).
"""
from __future__ import annotations

import pickle
import threading
from collections import Counter

from ..config import MODELS_DIR
from .normalize import Token, normalize, tokenize
from .script import SCRIPT_TO_LANG

_LOCK = threading.Lock()
_CRF = None
_LR = None

# Frequent romanised-Hindi function words and farm nouns: a tiny prior that rescues one-word inputs ("kab?", "kitna")
# and crop words the HingLID-trained CRF never saw ("dhaan" was tagged English). Applied at inference only; the reported
# LID scores are for the CRF alone.
HI_FUNCTION = set("""hai hain ho hoga hogi tha thi the kya kyu kyun kaise kaisa kaisi kab kahan kaha kitna kitni kitne kaun
konsa mera meri mere hamara hamari aap apna apni apne ka ki ke ko se me mein mai par pe aur ya bhi nahi nhi na raha rahi
rahe karna karo kare karu karun kar kiya liye chahiye batao bataye bataiye jankari jaankari bhai sahab ji abhi kal aaj
mausam barish fasal khet beej khad dawa dawai keeda kida rog bimari paani pani lag laga lagi gaya gayi gaye hua hui
dhaan dhan gehu gehun gehoon kapas makka makki bajra jowar sarson chana arhar moong urad ganna aloo tamatar pyaz pyaaz
mirch bhindi baingan lahsun dhabba dhabbe peela peeli pila pili bhura bhure safed keet sundi illi ilaj ilaaj upay
kheti kisan mandi bhav daam urvarak sinchai patti pattiyan patte jad phal phool katai buvai""".split())
EN_COMMON = set("""the is are was what which how when where why please tell me my about of in on for to and or with from
spray dose crop control price rate scheme weather rain seed fertilizer disease pest leaf leaves plant yellow brown""".split())
AMBIGUOUS = HI_FUNCTION & EN_COMMON   # "the", "me": both languages; the CRF decides from context


def _load():
    global _CRF, _LR
    with _LOCK:
        if _CRF is None:
            try:
                import pycrfsuite

                t = pycrfsuite.Tagger()
                t.open(str(MODELS_DIR / "lid" / "lid_crf.model"))
                _CRF = t
            except Exception:
                _CRF = False
        if _LR is None:
            try:
                with open(MODELS_DIR / "lid" / "lid_lr.pkl", "rb") as f:
                    _LR = pickle.load(f)
            except Exception:
                _LR = False


def token_lid(tokens: list[Token]) -> list[str]:
    _load()
    tags = ["UNIV"] * len(tokens)
    latin_idx = [i for i, t in enumerate(tokens) if t.kind == "word" and t.script == "Latn"]
    for i, t in enumerate(tokens):
        if t.kind == "word" and t.script not in ("Latn", "Zyyy"):
            tags[i] = SCRIPT_TO_LANG.get(t.script, "xx").upper()
    if latin_idx:
        words = [tokens[i].text for i in latin_idx]
        pred = None
        if _CRF:
            from .lid_features import crf_items

            pred = _CRF.tag(crf_items(words))
        elif _LR:
            pred = list(_LR["lr"].predict(_LR["vec"].transform([w.lower() for w in words])))
        for k, i in enumerate(latin_idx):
            w = tokens[i].text.lower()
            if w in AMBIGUOUS and pred is not None:
                tags[i] = pred[k]
            elif w in HI_FUNCTION:
                tags[i] = "HI"
            elif w in EN_COMMON:
                tags[i] = "EN"
            elif pred is not None:
                tags[i] = pred[k]
            else:
                tags[i] = "EN"
    return tags


def code_mixing_index(tags: list[str]) -> float:
    lang = [t for t in tags if t != "UNIV"]
    if not lang:
        return 0.0
    top = Counter(lang).most_common(1)[0][1]
    return round(100.0 * (1 - top / len(lang)), 1)


def analyse(text: str) -> dict:
    """Sentence-level language decision used to pick the reply language."""
    toks = tokenize(normalize(text))
    tags = token_lid(toks)
    c = Counter(t for t in tags if t != "UNIV")
    n = sum(c.values()) or 1
    scripts = Counter(t.script for t in toks if t.kind == "word")
    native = [(s, k) for s, k in scripts.most_common() if s not in ("Latn", "Zyyy")]
    if native and native[0][1] >= max(1, 0.3 * sum(scripts.values())):
        lang = SCRIPT_TO_LANG.get(native[0][0], "hi")
        reply = lang                     # answer in the user's native script
        style = "native"
    elif c.get("HI", 0) / n >= 0.3:
        lang, reply, style = "hi", "hi-Latn", "hinglish"
    else:
        lang, reply, style = "en", "en", "english"
    return {"tokens": [t.as_dict() for t in toks], "tags": tags, "counts": dict(c), "cmi": code_mixing_index(tags),
            "scripts": dict(scripts), "lang": lang, "reply_lang": reply, "style": style,
            "is_code_mixed": len([k for k, v in c.items() if v > 0]) > 1}
