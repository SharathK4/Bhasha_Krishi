"""One chat turn, end to end. `Pipeline.run` yields trace events that the website renders as the live architecture.

 input -> normalise/tokenise -> token-level LID (+CMI) -> [translate-test for other Indic languages]
       -> safety gate -> transliteration (Devanagari -> Roman unified view)
       -> NLU (MuRIL joint intent+NER, gazetteer, ontology canonicalisation) -> dialogue state (carry-over,
          ellipsis, anaphora, clarification)
       -> route: greeting | thanks | out-of-scope | clarify | weather | price | news | scheme | agronomy RAG
       -> RAG: query rewrite -> BM25 + dense -> RRF -> cross-encoder -> learned fusion + boosts -> compression
       -> faithfulness-constrained generation (Qwen3-4B) -> post-hoc verification -> citations + follow-ups
Event types: session, stage, token, answer, error.
"""
from __future__ import annotations

import json
import threading
import time
from typing import Iterator

import regex as re

from .config import KB_DIR, ONTOLOGY_DIR
from .generation import composer as C
from .generation import faithful as F
from .generation import llm as LLM
from .generation import mt as MT
from .nlu import gazetteer as GZ
from .nlu import nlu as NLU
from .nlu import safety as SAFE
from .nlu import state as ST
from .retrieval import hybrid as HY
from .retrieval.index import Embedder
from .services import mandi as MANDI
from .services import msp as MSP
from .services import news as NEWS
from .services import weather as W
from .text import lid as LID
from .text import translit as TR
from .text.normalize import normalize, tokenize

L3 = ("en", "hi-Latn", "hi")
AGRI_TYPES = {"CROP", "PEST", "DISEASE", "SYMPTOM", "CHEMICAL", "FERTILIZER", "VARIETY", "DOSAGE", "NPK"}
RAG_INTENTS = {"pest_disease", "nutrient_fertilizer", "varieties_seeds", "weed_management", "cultural_practice",
               "soil_testing", "mechanization", "animal_husbandry"}
CHEM_HINT = re.compile(r"\b(?:spray|dawa|dawai|davai|chhidkav|insecticide|fungicide|herbicide|pesticide|keetnashak|"
                       r"छिड़काव|दवा|कीटनाशक|फफूंदनाशक)\b", re.I)
FOCUS = [("latest", re.compile(r"\b(?:kist|kisht|instal+ment|kab|latest|next|agli|agla|naya|new|update|किस्त|कब|अगली)\b", re.I)),
         ("eligibility", re.compile(r"\b(?:eligib\w*|patra|paatra|kaun|who\s+can|yogya|पात्र|कौन)\b", re.I)),
         ("how_to_apply", re.compile(r"\b(?:apply|aavedan|avedan|register|registration|kaise|how|form|ekyc|e-kyc|आवेदन|कैसे)\b", re.I)),
         ("helpline", re.compile(r"\b(?:helpline|number|contact|phone|call|हेल्पलाइन|नंबर)\b", re.I))]
MSP_ALL = re.compile(r"\b(?:all|list|sabhi|saari|sare|sab|table|सभी|सूची)\b", re.I)


def _ms(t0: float) -> float:
    return round((time.time() - t0) * 1000, 1)


def stage(sid: str, label: str, data: dict, t0: float) -> dict:
    return {"type": "stage", "id": sid, "label": label, "ms": _ms(t0), "data": data}


class Pipeline:
    def __init__(self, use_llm: bool = True):
        self.use_llm = use_llm
        self.schemes = {s["id"]: s for s in json.loads((KB_DIR / "schemes.json").read_text(encoding="utf-8"))["schemes"]}
        onto = json.loads((ONTOLOGY_DIR / "ontology.json").read_text(encoding="utf-8"))["entries"]
        self.banned = [e for e in onto if e["type"] == "CHEMICAL" and e["meta"].get("banned_in_india")]
        self.banned_terms = sorted({a.lower() for e in self.banned for a in e["aliases"] if len(a) > 3})
        self.banned_names = sorted({e["canonical"] for e in self.banned})
        self.ready = {}
        self.lock = threading.Lock()

    # ------------------------------------------------------------------ warm-up
    def warmup(self, llm: bool = True):
        t = time.time()
        LID.analyse("mere gehu me peela rog hai")
        self.ready["lid"] = _ms(t)
        t = time.time(); TR.romanize_tokens(["गेहूं"], ["Deva"]); self.ready["translit"] = _ms(t)
        t = time.time(); GZ.get(); self.ready["gazetteer"] = _ms(t)
        t = time.time(); NLU.get(); self.ready["nlu"] = _ms(t)
        t = time.time(); HY.get().search("wheat yellow rust", k=3); self.ready["retrieval"] = _ms(t)
        if llm and self.use_llm:
            t = time.time(); LLM.get(); self.ready["llm"] = _ms(t)
        return self.ready

    # ------------------------------------------------------------------ analysis only (NLP lab endpoint)
    def analyze(self, text: str) -> dict:
        t0 = time.time()
        lid = LID.analyse(text)
        all_toks = tokenize(normalize(text))
        toks = [tk for tk in all_toks if tk.kind != "punct"]
        lid["tags"] = [g for tk, g in zip(all_toks, lid["tags"]) if tk.kind != "punct"]   # aligned with the tokens returned
        scripts = [tk.script for tk in toks]
        unified = TR.romanize_tokens([tk.text for tk in toks], scripts)
        nlu = NLU.get().analyse(toks, unified)
        return {"lid": {k: lid[k] for k in ("tags", "counts", "cmi", "lang", "reply_lang", "style", "is_code_mixed")},
                "tokens": [tk.as_dict() for tk in toks], "unified": unified,
                "translit": [[a.text, b] for a, b, s in zip(toks, unified, scripts) if s == "Deva"],
                "nlu": {k: nlu[k] for k in ("intent", "confidence", "top_intents", "override", "entities", "model")},
                "neural_tags": nlu.get("neural_tags"), "ms": _ms(t0)}

    # ------------------------------------------------------------------ main entry
    def run(self, text: str, sid: str | None = None, lang_override: str | None = None) -> Iterator[dict]:
        T0 = time.time()
        st = ST.STORE.get(sid)
        yield {"type": "session", "sid": st.sid}
        raw = (text or "").strip()[:600]
        ctx = {"T0": T0, "st": st, "raw": raw, "timings": {}}
        if not raw:
            yield self._final(ctx | {"reply": st.reply_lang or "en", "gen_lang": "en"}, C.t("welcome", st.reply_lang or "en"),
                              "template", followups=C.followups("greeting", {}, st.reply_lang or "en"))
            return

        # 1. normalisation + tokenisation
        t = time.time()
        norm = normalize(raw)
        toks_all = tokenize(norm)
        yield stage("normalize", "Normalisation & tokenisation",
                    {"raw": raw, "normalized": norm, "tokens": [tk.as_dict() for tk in toks_all]}, t)

        # 2. token-level language identification
        t = time.time()
        lid = LID.analyse(raw)
        lang, reply = lid["lang"], lid["reply_lang"]
        if lang == "hi" and lid["style"] == "native":
            lang = MT.refine_devanagari(raw)
            reply = "hi" if lang == "hi" else lang
        n_words = sum(1 for tk in toks_all if tk.kind == "word")
        sticky = False
        if not lang_override and st.turns >= 1 and n_words <= 3 and lid["style"] != "native":
            # a bare place name or "thanks" carries no language evidence: keep the conversation's language
            reply, sticky = st.reply_lang, True
            lang = "hi" if reply in ("hi-Latn", "hi") else ("en" if reply == "en" else lang)
        if lang_override:
            reply = lang_override
        st.reply_lang = reply
        gen_lang = reply if reply in L3 else "en"
        ctx.update(lang=lang, reply=reply, gen_lang=gen_lang)
        yield stage("lid", "Token-level language ID", {k: lid[k] for k in ("tags", "counts", "cmi", "scripts", "style", "is_code_mixed")}
                    | {"lang": lang, "reply_lang": reply, "sticky": sticky, "model": "CRF (char n-grams + context)"}, t)

        # 3. translate-test for Indic languages other than Hindi
        work, translated = raw, False
        if reply not in L3:
            t = time.time()
            tr = MT.get()
            if tr is not None:
                work = tr.translate([raw], lang, "en")[0]
                translated = True
            yield stage("translate", "Translate-test (NLLB-200)", {"from": MT.LANG_NAME.get(lang, lang), "to": "English",
                                                                   "text": work, "ok": translated}, t)
        ctx.update(work=work, translated=translated)

        # 4. safety gate
        t = time.time()
        s = SAFE.check(raw, gen_lang)
        if not s.blocked and translated:
            s = SAFE.check(work, gen_lang)
        yield stage("safety", "Safety gate", s.as_dict(), t)
        if s.blocked:
            cards = {"helplines": SAFE.HELPLINES} if s.category in ("distress", "poisoning") else {}
            yield self._final(ctx, s.response, f"safety:{s.category}", cards=cards)
            return

        # 5. transliteration to a unified Roman view
        t = time.time()
        toks = [tk for tk in (tokenize(normalize(work)) if translated else toks_all) if tk.kind != "punct"]
        if not toks:
            ctx["final_intent"] = "out_of_scope"
            yield self._final(ctx, C.t("oos", gen_lang), "template", followups=C.followups("greeting", {}, gen_lang))
            return
        scripts = [tk.script for tk in toks]
        unified = TR.romanize_tokens([tk.text for tk in toks], scripts)
        ctx.update(toks=toks, unified=unified)
        yield stage("translit", "Transliteration", {"pairs": [[a.text, b] for a, b, sc in zip(toks, unified, scripts) if sc == "Deva"],
                                                    "unified": " ".join(unified), "model": "char-level Transformer (Dakshina)"}, t)

        # 6. NLU
        t = time.time()
        expect = {"LOCATION"} if st.pending == "location" else ({"CROP"} if st.pending == "crop" else None)
        nlu = NLU.get().analyse(toks, unified, expect)
        yield stage("nlu", "Intent & entities", {k: nlu[k] for k in ("intent", "confidence", "top_intents", "override", "entities", "model")}, t)

        # 7. dialogue state
        t = time.time()
        prev_user = next((h["text"] for h in reversed(st.history) if h["role"] == "user"), "")
        trace = ST.update(st, nlu, unified)
        intent = trace["intent"]
        ents = nlu["entities"]
        agri = [e for e in ents if e["type"] in AGRI_TYPES]
        note = ""
        if intent == "out_of_scope" and (agri or any(e["type"] == "SCHEME" for e in ents)):
            intent = next((x["intent"] for x in nlu["top_intents"] if x["intent"] not in ("out_of_scope", "greeting", "thanks")),
                          "pest_disease")
            note = "out-of-scope overridden: agricultural entities present"
        # a disease/pest without any crop (and none carried over) -> ask which crop
        problem = any(e["type"] in ("DISEASE", "PEST", "SYMPTOM") for e in ents)
        if intent == "pest_disease" and problem and "crop" not in st.slots and len(unified) <= 9 and not trace["clarify"]:
            st.pending, st.pending_intent = "crop", "pest_disease"
            trace["clarify"] = "crop_problem"
        trace["intent"] = intent
        ctx.update(nlu=nlu, trace=trace, intent=intent, ents=ents, agri=agri, prev_user=prev_user)
        yield stage("state", "Dialogue state", trace | {"pending": st.pending, "note": note, "turn": st.turns}, t)

        # 8. route
        route = self._route(ctx)
        yield stage("route", "Router", {"route": route, "intent": intent}, time.time())
        handler = getattr(self, f"_h_{route}")
        try:
            yield from handler(ctx)
        except Exception as e:  # never leave the user without an answer
            import traceback
            traceback.print_exc()
            yield {"type": "error", "message": repr(e)}
            yield self._final(ctx, C.t("no_answer", gen_lang), "error")

    # ------------------------------------------------------------------ routing
    def _route(self, ctx) -> str:
        intent, trace = ctx["intent"], ctx["trace"]
        if trace["clarify"]:
            return "clarify"
        if intent in ("greeting", "thanks", "out_of_scope", "weather", "news"):
            return {"out_of_scope": "oos"}.get(intent, intent)
        if intent == "market_price":
            return "price"
        if intent == "govt_scheme":
            return "scheme"
        return "rag"

    # ------------------------------------------------------------------ simple handlers
    def _h_greeting(self, ctx):
        yield self._final(ctx, C.t("welcome", ctx["gen_lang"]), "template", followups=C.followups("greeting", {}, ctx["gen_lang"]))

    def _h_thanks(self, ctx):
        yield self._final(ctx, C.t("thanks", ctx["gen_lang"]), "template")

    def _h_oos(self, ctx):
        ctx["final_intent"] = "out_of_scope"
        yield self._final(ctx, C.t("oos", ctx["gen_lang"]), "template", followups=C.followups("out_of_scope", {}, ctx["gen_lang"]))

    def _h_clarify(self, ctx):
        key = {"location": "clarify_location", "crop": "clarify_crop", "crop_problem": "clarify_crop_problem"}[ctx["trace"]["clarify"]]
        chips = {"clarify_location": ["Ludhiana", "Nashik", "Guntur", "Karnal"],
                 "clarify_crop": ["gehun", "dhan", "sarson", "kapas"] if ctx["gen_lang"] != "en" else ["wheat", "paddy", "mustard", "cotton"],
                 "clarify_crop_problem": ["gehun", "dhan", "tamatar", "kapas"] if ctx["gen_lang"] != "en" else ["wheat", "paddy", "tomato", "cotton"]}[key]
        yield self._final(ctx, C.t(key, ctx["gen_lang"]), "clarify", followups=chips)

    # ------------------------------------------------------------------ weather
    def _h_weather(self, ctx):
        st, gl = ctx["st"], ctx["gen_lang"]
        loc = st.slots.get("location")
        t = time.time()
        meta = loc.get("meta") or {}
        state = meta.get("state", "") if meta.get("level") == "district" else ""
        rep = W.weather_report(loc["canonical"], state)
        yield stage("service", "Live weather (Open-Meteo)", {"place": loc["canonical"], "state": state, "ok": bool(rep),
                                                             "advisories": len(rep["advisories"]) if rep else 0}, t)
        if not rep:
            st.slots.pop("location", None)
            st.pending, st.pending_intent = "location", "weather"
            yield self._final(ctx, C.t("place_not_found", gl, place=loc["text"]), "service", followups=["Ludhiana", "Nashik", "Karnal"])
            return
        names = C.entity_names(ctx["ents"], gl)
        yield self._final(ctx, C.weather_text(rep, gl), "service", cards={"weather": rep},
                          followups=C.followups("weather", names, gl))

    # ------------------------------------------------------------------ prices
    def _h_price(self, ctx):
        st, gl, raw = ctx["st"], ctx["gen_lang"], ctx["raw"]
        crop = st.slots.get("crop")
        t = time.time()
        if not crop:
            tab = MSP.all_current()
            lines = []
            for s in tab:
                lines.append(f"**{s['season']}** ({s['decision_date']}): " + ", ".join(f"{c['crop']} ₹{c['msp']:,}" for c in s["crops"]))
            head = {"en": "Current MSP (₹/quintal):", "hi-Latn": "Vartamaan MSP (₹/quintal):", "hi": "वर्तमान MSP (₹/क्विंटल):"}[C.lang3(gl)]
            yield stage("service", "MSP table", {"seasons": [s["season"] for s in tab]}, t)
            yield self._final(ctx, head + "\n" + "\n".join(f"- {l}" for l in lines), "service", cards={"msp_table": tab},
                              followups=C.followups("market_price", {}, gl))
            return
        name = crop["canonical"] if gl == "en" else crop["text"]
        rows = MSP.lookup(crop["canonical"])
        loc = st.slots.get("location") or {}
        meta = loc.get("meta") or {}
        state = loc.get("canonical", "") if meta.get("level") == "state" else meta.get("state", "")
        district = loc.get("canonical", "") if meta.get("level") == "district" else ""
        want_mandi = (not rows) or re.search(r"\b(?:mandi|bhav|bhaav|rate|market|today|aaj|मंडी|भाव)\b", raw, re.I)
        mres = MANDI.prices(crop["canonical"], state, district, timeout=6) if want_mandi else None
        yield stage("service", "MSP + Agmarknet", {"crop": crop["canonical"], "msp_rows": len(rows),
                                                   "mandi": (mres or {}).get("ok"), "mandi_reason": (mres or {}).get("reason", "")}, t)
        parts = []
        if rows:
            parts.append(C.msp_text(rows, name, gl))
        if mres is not None:
            parts.append(C.mandi_text(mres, name, gl))
        if not rows and (mres is None or not mres.get("ok")):
            parts.insert(0, {"en": f"MSP is not announced for {name} (MSP covers 22 notified crops).",
                             "hi-Latn": f"{name} ke liye MSP ghoshit nahi hota (MSP 22 adhisuchit faslon par hai).",
                             "hi": f"{name} के लिए MSP घोषित नहीं होता (MSP 22 अधिसूचित फसलों पर है)।"}[C.lang3(gl)])
        yield self._final(ctx, "\n\n".join(parts), "service", cards={"msp": rows, "mandi": mres},
                          followups=C.followups("market_price", {"crop": name}, gl))

    # ------------------------------------------------------------------ news
    def _h_news(self, ctx):
        st, gl = ctx["st"], ctx["gen_lang"]
        t = time.time()
        topic = ""
        for e in ctx["ents"]:
            if e["type"] in ("SCHEME", "CROP"):
                topic = self.schemes[e["id"]]["name"].split(" (")[0] if e["type"] == "SCHEME" and e["id"] in self.schemes else e["canonical"]
                break
        if not topic and re.search(r"\bmsp\b", ctx["raw"], re.I):
            topic = "MSP"
        res = NEWS.headlines(topic, "hi" if gl == "hi" else "en", k=6)
        yield stage("service", "Google News RSS", {"topic": topic or "agriculture", "items": len(res.get("items", []))}, t)
        yield self._final(ctx, C.news_text(res, gl), "service", cards={"news": res}, followups=C.followups("news", {}, gl))

    # ------------------------------------------------------------------ schemes
    def _h_scheme(self, ctx):
        st, gl = ctx["st"], ctx["gen_lang"]
        ent = next((e for e in ctx["ents"] if e["type"] == "SCHEME"), None)
        sid = ent["id"] if ent else (st.slots.get("scheme", {}).get("id") if "scheme" in ctx["trace"]["carried"] else "")
        card = self.schemes.get(sid)
        if not card:
            yield from self._h_rag(ctx, sources={"Scheme card", "myScheme", "KCC"})
            return
        focus = next((name for name, rx in FOCUS if rx.search(ctx["work"])), "")
        fields = ["latest", "benefit", "eligibility", "how_to_apply", "helpline"]
        if focus:
            fields = [focus] + [f for f in fields if f != focus][:2]
        text = " ".join(f"{f.replace('_', ' ').title()}: {card[f]}" for f in fields if card.get(f))
        contexts = [{"ref": 1, "id": card["id"], "source": "Scheme card", "title": card["name"], "text": text[:1800],
                     "url": card.get("portal", ""), "year": 2026, "support": 0}]
        yield stage("retrieval", "Scheme knowledge card", {"scheme": card["name"], "focus": focus or "overview",
                                                           "hits": [{"id": card["id"], "source": "Scheme card", "title": card["name"],
                                                                     "final": 1.0, "reasons": ["exact scheme entity"]}]}, time.time())
        names = C.entity_names(ctx["ents"], gl) | {"scheme": card["name"].split(" (")[0]}
        header = f"**{card['name']}**"
        yield from self._generate(ctx, contexts, names, header=header, cards={"scheme": card},
                                  fallback=C.scheme_text(card, gl, focus), followups=C.followups("govt_scheme", names, gl))

    # ------------------------------------------------------------------ agronomy RAG
    def _h_rag(self, ctx, sources: set[str] | None = None):
        st, gl, nlu, trace = ctx["st"], ctx["gen_lang"], ctx["nlu"], ctx["trace"]
        work, unified = ctx["work"], ctx["unified"]
        t = time.time()
        # contextual query rewriting for follow-ups (ellipsis / anaphora / clarification answers)
        q = work
        rewrite = ""
        own = {e["type"] for e in ctx["ents"] if e["type"] in ("CROP", "DISEASE", "PEST", "SYMPTOM", "SCHEME")}
        carried_topic = [x for x in ("crop", "disease", "pest") if x in trace["carried"]]
        follow = (trace["intent_from"] != "classifier" or bool(trace["resolved"])
                  or (not own and bool(carried_topic) and len(unified) <= 6))
        if follow:
            carried = [st.slots[x]["canonical"] for x in ("crop", "disease", "pest", "chemical") if x in st.slots and x in trace["carried"]]
            # reuse the previous question's wording, minus the entities this turn replaces ("aur sarson me?")
            base = self._strip_types(ctx["prev_user"], own) if len(unified) <= 6 and ctx["prev_user"] else ""
            q = " ".join(x for x in (base, work, " ".join(carried)) if x).strip()
            rewrite = q
        ctx["q"] = q
        canon = []
        for e in ctx["ents"]:
            if e["type"] in ("CROP", "DISEASE", "PEST", "SYMPTOM", "CHEMICAL", "FERTILIZER", "SCHEME") and e.get("canonical"):
                canon.append(e["canonical"])
        for sname in ("crop", "disease", "pest"):
            if sname in st.slots and st.slots[sname]["canonical"] not in canon:
                canon.append(st.slots[sname]["canonical"])
        roman = " ".join(unified)
        query = q + (f" | {roman}" if roman.lower() != q.lower() else "") + (f" | {', '.join(canon)}" if canon else "")
        crops = []
        if "crop" in st.slots:
            c = st.slots["crop"]
            crops = [c["canonical"]] + ([c["meta"]["kcc"]] if (c.get("meta") or {}).get("kcc") else [])
        loc = st.slots.get("location") or {}
        meta = loc.get("meta") or {}
        state = loc.get("canonical", "") if meta.get("level") == "state" else meta.get("state", "")
        R = HY.get()
        res = R.search(query, k=6, intent=ctx["intent"], crops=crops, state=state, sources=sources, banned_terms=self.banned_terms)
        hits = res["hits"]
        best_ce = max((h.rerank for h in hits), default=0.0)
        yield stage("retrieval", "Hybrid retrieval", {"query": query, "rewrite": rewrite, "n_bm25": res["n_bm25"], "n_dense": res["n_dense"],
                                                      "n_fused": res["n_fused"], "n_reranked": res["n_reranked"], "timings": res["timings"],
                                                      "fusion": R.fusion, "best_cross_encoder": round(best_ce, 3),
                                                      "hits": [h.as_dict(280) for h in hits]}, t)
        names = C.entity_names(ctx["ents"], gl)
        for sname, typ in (("crop", "crop"), ("disease", "problem"), ("pest", "problem")):
            if typ not in names and sname in st.slots:
                names[typ] = st.slots[sname]["canonical"] if gl == "en" else st.slots[sname]["text"]
        # relevance gate: nothing relevant and nothing agricultural in the question -> out of scope / no answer
        if not hits or (best_ce < 0.08 and not ctx["agri"]):
            key = "oos" if not ctx["agri"] and nlu["confidence"] < 0.6 else "no_answer"
            if key == "oos":
                ctx["final_intent"] = "out_of_scope"   # the first guess (e.g. a low-confidence "scheme") was not what happened
            yield self._final(ctx, C.t(key, gl), "template", followups=C.followups("greeting" if key == "oos" else ctx["intent"], names, gl))
            return
        # never quote a passage that recommends a banned pesticide (they are already down-ranked)
        safe_hits = [h for h in hits if not any(b in h.doc["body"].lower() for b in self.banned_terms)]
        dropped_banned = len(hits) - len(safe_hits)
        hits = safe_hits or hits
        t = time.time()
        contexts = HY.compress(q, hits[:5], budget_chars=1700, per_doc=3)
        yield stage("compress", "Context compression", {"contexts": contexts, "orig_chars": sum(c["orig_chars"] for c in contexts),
                                                        "kept_chars": sum(c["kept_chars"] for c in contexts),
                                                        "dropped_banned_pesticide_passages": dropped_banned}, t)
        about = C.ABOUT[C.lang3(gl)](names.get("crop", ""), names.get("problem", ""))
        header = C.t("advice_header", gl, about=about)
        notes = []
        for e in ctx["ents"]:
            if e["type"] == "CHEMICAL" and any(b["id"] == e["id"] for b in self.banned):
                chem = next(b for b in self.banned if b["id"] == e["id"])
                notes.append(SAFE.banned_warning(chem, C.lang3(gl)))
        yield from self._generate(ctx, contexts, names, header=header, pre_notes=notes,
                                  fallback=C.extractive(contexts, gl, names), followups=C.followups(ctx["intent"], names, gl))

    # ------------------------------------------------------------------ generation + verification
    def _generate(self, ctx, contexts, names, header="", pre_notes=None, fallback="", cards=None, followups=None):
        gl, translated = ctx["gen_lang"], ctx["translated"]
        llm = LLM.get() if self.use_llm else None
        pre = "\n\n".join(pre_notes or [])
        lead = (pre + "\n\n" if pre else "") + (header + "\n" if header else "")
        body, mode, ver, gstats = fallback, "extractive", None, {}
        if llm is not None:
            t = time.time()
            yield stage("generate", "Constrained generation", {"model": llm.name, "reply_lang": gl, "sources": len(contexts),
                                                               "constraints": ["number trie (source numbers only)", "script guard",
                                                                               "copy bias", "banned-pesticide block"]}, t)
            if not translated:
                yield {"type": "token", "text": lead}
            buf = ""
            try:
                for piece in llm.stream(ctx.get("q") or ctx["work"], contexts, gl, note=self._note(ctx), banned_terms=self.banned_names,
                                        stats=gstats):
                    buf += piece
                    if not translated:
                        yield {"type": "token", "text": piece}
            except Exception as e:
                gstats["error"] = repr(e)
            t = time.time()
            ver = F.verify(buf, contexts, ctx.get("q") or ctx["work"], embedder=Embedder.get())
            ok = ver["kept"] and len(ver["kept"]) >= max(1, (len(ver["units"]) - ver.get("duplicates", 0) - ver.get("referrals", 0)) // 2)
            if ok:
                # lead with the advice from the best-ranked source (refs are numbered in retrieval order)
                kept = sorted(ver["kept"], key=lambda u: min(u["refs"]) if u["refs"] else 99)
                body, mode = F.render(kept), "llm"
            else:
                mode = "extractive (LLM output failed verification)"
            yield stage("verify", "Faithfulness verification", {"units": ver["units"], "faithfulness": ver["faithfulness"],
                                                                "dropped": ver["dropped"], "duplicates": ver.get("duplicates", 0), "referrals": ver.get("referrals", 0), "decision": mode, "decoding": gstats}, t)
        # the fallback composers carry their own heading; the LLM path streams `lead` before its bullets
        text = (lead + body) if mode == "llm" else ((pre + "\n\n" if pre else "") + body)
        if ctx.get("intent") in ("pest_disease", "weed_management") or CHEM_HINT.search(body):
            text += "\n\n> " + C.t("ppe", gl) + " " + C.t("verify_note", gl)
        cited = set(int(x) for x in re.findall(r"\[(\d+)\]", body))
        cits = [c for c in contexts if c["ref"] in cited] or contexts[:3]
        yield self._final(ctx, text, mode, citations=cits, cards=cards, followups=followups, verify=ver)

    @staticmethod
    def _strip_types(text: str, types: set[str]) -> str:
        if not text or not types:
            return text
        toks = [tk for tk in tokenize(normalize(text)) if tk.kind != "punct"]
        drop = {i for sp in GZ.get().tag(toks) if sp.type in types for i in range(sp.start, sp.end)}
        return " ".join(tk.text for i, tk in enumerate(toks) if i not in drop)

    @staticmethod
    def _note(ctx) -> str:
        st, trace = ctx["st"], ctx["trace"]
        bits = [f"{k}: {v['canonical']}" for k, v in st.slots.items() if k in ("crop", "disease", "pest", "location", "scheme")]
        if trace.get("resolved"):
            bits.append(f"pronoun resolved {trace['resolved']}")
        return "; ".join(bits)

    # ------------------------------------------------------------------ final answer
    def _final(self, ctx, text, mode, citations=None, cards=None, followups=None, verify=None) -> dict:
        st, reply = ctx["st"], ctx.get("reply", "en")
        followups = followups or []
        if reply not in L3 and text:
            tr = MT.get()
            if tr is not None:
                lines = text.split("\n")
                idx = [i for i, l in enumerate(lines) if l.strip() and not l.strip().startswith("http")]
                plain = [re.sub(r"^\s*(?:[-*>]\s*)", "", lines[i]) for i in idx]
                out = tr.translate(plain, "en", ctx.get("lang", reply))
                for i, o in zip(idx, out):
                    prefix = re.match(r"^\s*(?:[-*>]\s*)?", lines[i]).group(0)
                    lines[i] = prefix + o
                text = "\n".join(lines)
                if followups:
                    followups = tr.translate(followups, "en", ctx.get("lang", reply))
        ST.add_turn(st, "user", ctx.get("raw", ""))
        ST.add_turn(st, "assistant", text)
        total = _ms(ctx["T0"])
        return {"type": "answer", "text": text, "mode": mode, "lang": reply, "intent": ctx.get("final_intent") or ctx.get("intent"), "citations": citations or [], "cards": cards or {},
                "followups": followups, "verify": {"faithfulness": verify["faithfulness"], "dropped": verify["dropped"]} if verify else None,
                "state": {"slots": {k: v["canonical"] for k, v in st.slots.items()}, "pending": st.pending, "turn": st.turns},
                "total_ms": total}


_P: Pipeline | None = None
_PL = threading.Lock()


def get() -> Pipeline:
    global _P
    with _PL:
        if _P is None:
            _P = Pipeline()
    return _P
