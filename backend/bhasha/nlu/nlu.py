"""NLU inference: intent + entities.

Primary model: MuRIL joint intent/NER (training/train_nlu.py). Fallback: TF-IDF logistic regression
(training/train_intent_baselines.py). Entities = union of the gazetteer (high precision, canonical ids)
and the neural tagger (catches unseen spellings); neural-only spans are canonicalised against the
ontology (exact -> fuzzy) and kept even when unresolved. A small set of transparent keyword rules can
override the classifier for unambiguous cues (e.g. a SCHEME entity -> govt_scheme); overrides are
reported in the trace.
"""
from __future__ import annotations

import json
import pickle
import threading

import numpy as np
import regex as re

from ..config import MODELS_DIR, NLU_BACKBONE, device
from ..text.normalize import Token
from . import gazetteer as gz

GREETING = re.compile(r"^(?:hi+|hello+|hey+|namaste|namaskar|namaskaram|ram\s*ram|jai\s*(?:shri\s*)?(?:ram|kisan)|sat\s*sri\s*akal|"
                      r"good\s*(?:morning|evening|afternoon)|pranam|salaam|vanakkam|नमस्ते|नमस्कार|राम राम|प्रणाम)[\s!.?]*$", re.I)
THANKS = re.compile(r"^(?:thanks?|thank\s*you|dhanyavaad|dhanyavad|dhanyawad|shukriya|bahut\s+badhiya|ok+|okay|theek\s+hai|"
                    r"bye|alvida|धन्यवाद|शुक्रिया|ठीक है)[\s!.?]*$", re.I)
RULES = [
    ("news", re.compile(r"\b(?:news|khabar|khabren|samachar|headlines?|latest\s+update|taaza|taza|ताज़ा|ख़बर|खबर|समाचार)\b", re.I)),
    ("weather", re.compile(r"\b(?:weather|mausam|mosam|barish|baarish|baris|rain(?:fall)?|forecast|temperature|tapman|aandhi|ola|"
                           r"मौसम|बारिश|वर्षा|तापमान)\b", re.I)),
    ("market_price", re.compile(r"\b(?:msp|minimum\s+support|samarthan\s+mulya|mandi\s+(?:bhav|rate|price)|bhav|bhaav|rate|"
                                r"price|daam|keemat|kimat|भाव|मंडी|समर्थन\s+मूल्य|दाम|कीमत)\b", re.I)),
]


class _Joint:
    """MuRIL encoder + intent head + NER head (same layout as training/train_nlu.py)."""

    def __init__(self, d):
        import torch
        import torch.nn as nn
        from transformers import AutoModel, AutoTokenizer

        lab = json.loads((d / "labels.json").read_text(encoding="utf-8"))
        self.intents, self.tags = lab["intents"], lab["tags"]
        self.tok = AutoTokenizer.from_pretrained(lab.get("backbone", NLU_BACKBONE))

        class M(nn.Module):
            def __init__(s):
                super().__init__()
                s.enc = AutoModel.from_pretrained(lab.get("backbone", NLU_BACKBONE))
                h = s.enc.config.hidden_size
                s.drop = nn.Dropout(0.1)
                s.intent = nn.Linear(h, len(self.intents))
                s.ner = nn.Linear(h, len(self.tags))

            def forward(s, ids, att):
                out = s.enc(input_ids=ids, attention_mask=att).last_hidden_state
                return s.intent(out[:, 0]), s.ner(out)

        self.dev = device()
        self.m = M()
        sd = torch.load(d / "model.pt", map_location="cpu")
        self.m.load_state_dict({k: v.float() for k, v in sd.items()})
        self.m.to(self.dev).eval()
        if self.dev == "cuda":
            self.m.half()
        self.lock = threading.Lock()

    def predict(self, words: list[str]):
        import torch

        enc = self.tok(words, is_split_into_words=True, truncation=True, max_length=64, return_tensors="pt")
        wid = enc.word_ids(0)
        with self.lock, torch.inference_mode():
            il, tl = self.m(enc["input_ids"].to(self.dev), enc["attention_mask"].to(self.dev))
        p = il.float().softmax(-1)[0].cpu().numpy()
        tp = tl.float().softmax(-1)[0].cpu().numpy()
        tags, conf, prev = ["O"] * len(words), [1.0] * len(words), None
        for pos, w in enumerate(wid):
            if w is not None and w != prev and w < len(words):
                k = int(tp[pos].argmax())
                tags[w], conf[w] = self.tags[k], float(tp[pos, k])
            prev = w
        # repair BIO
        out, last = [], "O"
        for t in tags:
            if t.startswith("I-") and last[2:] != t[2:]:
                t = "B-" + t[2:]
            out.append(t); last = t
        return p, out, conf


class NLU:
    def __init__(self):
        self.gaz = gz.get()
        self.joint = None
        self.tfidf = None
        d = MODELS_DIR / "nlu_muril"
        if (d / "model.pt").exists():
            try:
                self.joint = _Joint(d)
            except Exception as e:  # pragma: no cover
                print("MuRIL joint model unavailable:", e)
        p = MODELS_DIR / "intent_baselines" / "tfidf_lr_clean.pkl"
        if p.exists():
            with open(p, "rb") as f:
                self.tfidf = pickle.load(f)
        # ensemble weight for MuRIL vs TF-IDF intent probabilities, tuned on the dev split (eval/eval_intent_ensemble.py)
        ens = d / "ensemble.json"
        self.w_muril = json.loads(ens.read_text())["w_muril"] if ens.exists() else 1.0
        if self.joint and self.tfidf and 0 < self.w_muril < 1:
            self.model_name = f"MuRIL joint + TF-IDF LR ensemble (w={self.w_muril:.1f})"
        else:
            self.model_name = "MuRIL joint (intent+NER)" if self.joint else ("TF-IDF + LR" if self.tfidf else "rules")

    def intent_probs(self, text: str, words: list[str]):
        if self.joint:
            p, tags, conf = self.joint.predict(words)
            probs = dict(zip(self.joint.intents, map(float, p)))
            if self.tfidf and 0 < self.w_muril < 1:
                pt = self.tfidf["model"].predict_proba(self.tfidf["features"].transform([text]))[0]
                ptd = dict(zip(self.tfidf["labels"], map(float, pt)))
                probs = {k: self.w_muril * v + (1 - self.w_muril) * ptd.get(k, 0.0) for k, v in probs.items()}
            return probs, tags, conf
        if self.tfidf:
            p = self.tfidf["model"].predict_proba(self.tfidf["features"].transform([text]))[0]
            return dict(zip(self.tfidf["labels"], map(float, p))), None, None
        return {"pest_disease": 1.0}, None, None

    def analyse(self, toks: list[Token], unified_words: list[str], expect: set[str] | None = None) -> dict:
        words = [t.text for t in toks]
        text_u = " ".join(unified_words)
        probs, mtags, mconf = self.intent_probs(text_u, unified_words) if unified_words else ({}, None, None)
        ranked = sorted(probs.items(), key=lambda kv: -kv[1])
        intent, conf = (ranked[0] if ranked else ("out_of_scope", 0.0))
        # ---- entities: gazetteer on original + unified surfaces, plus neural spans
        spans = self.gaz.tag(toks, expect=expect, alt_words=unified_words)
        covered = {i for s in spans for i in range(s.start, s.end)}
        neural = []
        if mtags:
            i = 0
            while i < len(mtags):
                if mtags[i].startswith("B-"):
                    typ, j = mtags[i][2:], i + 1
                    while j < len(mtags) and mtags[j] == f"I-{typ}":
                        j += 1
                    if not any(k in covered for k in range(i, j)) and typ not in ("DOSAGE",):
                        surf = " ".join(unified_words[i:j])
                        eid, canon, how, sc = self.gaz.canonicalize(surf, typ)
                        if typ == "LOCATION" and not eid:
                            i = j; continue  # unresolved places are too noisy to keep
                        s = gz.Span(i, j, " ".join(words[i:j]), typ, eid, canon, "model" if how == "unresolved" else f"model+{how}",
                                    float(np.mean(mconf[i:j])), toks[i].start, toks[j - 1].end)
                        neural.append(s)
                    i = j
                else:
                    i += 1
        spans = sorted(spans + neural, key=lambda s: s.start)
        # ---- rule layer
        override = ""
        low = text_u.lower()
        if GREETING.match(low) or GREETING.match(" ".join(words)):
            intent, conf, override = "greeting", 1.0, "greeting pattern"
        elif THANKS.match(low) or THANKS.match(" ".join(words)):
            intent, conf, override = "thanks", 1.0, "thanks pattern"
        else:
            types = {s.type for s in spans}
            news_hit = RULES[0][1].search(low) or RULES[0][1].search(" ".join(words))
            if news_hit:
                intent, override = "news", "news keyword"
            elif "SCHEME" in types and intent not in ("govt_scheme",):
                intent, override = "govt_scheme", "scheme entity"
            elif types & {"PEST", "DISEASE"} and intent != "pest_disease" and conf < 0.9:
                # a named pest or disease is the strongest cue there is ("baarish ke baad peela rog")
                intent, override = "pest_disease", "pest/disease entity"
            else:
                for name, rx in RULES[1:]:
                    if (rx.search(low) or rx.search(" ".join(words))) and intent != name and conf < 0.9:
                        # a price word next to a crop, or a weather word, is unambiguous
                        if name == "market_price" and "CROP" not in types and "msp" not in low:
                            continue
                        intent, override = name, f"{name} keyword"
                        break
                weak = ("out_of_scope", "mechanization", "animal_husbandry", "cultural_practice", "varieties_seeds", "govt_scheme")
                if not override and conf < 0.8 and intent in weak:
                    if "FERTILIZER" in types or "NPK" in types:
                        intent, override = "nutrient_fertilizer", "fertilizer entity"
                    elif "CHEMICAL" in types or "SYMPTOM" in types:
                        intent, override = "pest_disease", "symptom/chemical entity"
        return {"intent": intent, "confidence": round(float(conf), 4),
                "top_intents": [{"intent": k, "p": round(v, 4)} for k, v in ranked[:3]],
                "override": override, "entities": [s.as_dict() for s in spans], "model": self.model_name,
                "neural_tags": mtags}


_N: NLU | None = None
_NL = threading.Lock()


def get() -> NLU:
    global _N
    with _NL:
        if _N is None:
            _N = NLU()
    return _N
