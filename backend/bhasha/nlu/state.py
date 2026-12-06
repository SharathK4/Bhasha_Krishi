"""Dialogue state tracking: slot carry-over, anaphora/ellipsis resolution and clarification questions.

Slots: crop, pest, disease, chemical, scheme, location (district/state), season.
  * carry-over   "mere gehu me peela rog hai" ... "uske liye dawa?"  -> crop/disease persist
  * ellipsis     "wheat ka MSP?" ... "aur sarson ka?"                 -> previous intent, new crop
  * anaphora     "iska / uska / is par / that / it"                    -> last mentioned entity
  * clarify      weather without a place, price without a crop       -> ask, remember the pending slot
"""
from __future__ import annotations

import threading
import time
import uuid
from dataclasses import asdict, dataclass, field

import regex as re

ANAPHORA = re.compile(r"\b(?:iska|iske|iski|uska|uske|uski|isme|usme|ispe|uspe|is\s+par|us\s+par|is\s+fasal|us\s+fasal|"
                      r"it|its|that|this\s+(?:one|crop|disease|pest)|same|wahi|vahi|yahi|इसका|उसका|इसमें|उसमें|इस\s+पर)\b", re.I)
ELLIPSIS = re.compile(r"^(?:aur|and|or|what\s+about|how\s+about|phir|toh|to|ab|और|तो)\b", re.I)
SLOT_TYPES = {"CROP": "crop", "PEST": "pest", "DISEASE": "disease", "CHEMICAL": "chemical", "SCHEME": "scheme",
              "LOCATION": "location", "SEASON": "season", "FERTILIZER": "fertilizer", "VARIETY": "variety"}
NEEDS = {"weather": ["location"], "market_price": ["crop"]}


@dataclass
class State:
    sid: str
    slots: dict = field(default_factory=dict)        # slot -> {"canonical", "id", "text", "turn", "meta"}
    last_intent: str = ""
    pending: str = ""                                 # slot we asked the user for
    pending_intent: str = ""
    turns: int = 0
    history: list = field(default_factory=list)       # [{"role","text"}]
    reply_lang: str = "en"
    updated: float = field(default_factory=time.time)

    def view(self):
        d = asdict(self)
        d["history"] = d["history"][-6:]
        return d


class StateStore:
    def __init__(self, ttl: int = 3 * 3600):
        self.ttl = ttl
        self.s: dict[str, State] = {}
        self.lock = threading.Lock()

    def get(self, sid: str | None) -> State:
        with self.lock:
            now = time.time()
            for k in [k for k, v in self.s.items() if now - v.updated > self.ttl]:
                del self.s[k]
            if not sid or sid not in self.s:
                sid = sid or uuid.uuid4().hex[:12]
                self.s[sid] = State(sid)
            return self.s[sid]

    def reset(self, sid: str):
        with self.lock:
            self.s.pop(sid, None)


STORE = StateStore()


def update(st: State, nlu: dict, words: list[str]) -> dict:
    """Merge this turn's NLU into the state. Returns a trace dict describing what was resolved."""
    st.turns += 1
    st.updated = time.time()
    trace = {"carried": [], "filled": [], "resolved": "", "clarify": "", "intent_from": "classifier"}
    ents = nlu["entities"]
    new_slots = {}
    for e in ents:
        slot = SLOT_TYPES.get(e["type"])
        if slot and slot not in new_slots:
            new_slots[slot] = {"canonical": e["canonical"], "id": e["id"], "text": e["text"], "turn": st.turns, "meta": e.get("meta", {})}
    text = " ".join(words)
    intent = nlu["intent"]
    # answering a clarification question?
    if st.pending and st.pending in new_slots:
        trace["filled"].append(st.pending)
        if intent not in ("greeting", "thanks") and (nlu["confidence"] < 0.85 or len(words) <= 4):
            intent = st.pending_intent
            trace["intent_from"] = f"pending clarification ({st.pending})"
        st.pending, st.pending_intent = "", ""
    elif st.pending and len(words) <= 3 and st.pending == "location" and not new_slots:
        # unknown place name typed as an answer to "which district?" - keep the raw text
        new_slots["location"] = {"canonical": text, "id": "", "text": text, "turn": st.turns, "meta": {"unverified": True}}
        intent = st.pending_intent
        trace["filled"].append("location (free text)")
        trace["intent_from"] = "pending clarification (location)"
        st.pending, st.pending_intent = "", ""
    # ellipsis: "aur sarson ka?" -> reuse the previous intent with the new entity
    is_ellipsis = bool(ELLIPSIS.match(text)) or len(words) <= 3
    if is_ellipsis and new_slots and st.last_intent and nlu.get("override", "") == "" \
            and nlu["confidence"] < 0.9 and intent not in ("greeting", "thanks") and trace["intent_from"] == "classifier":
        intent = st.last_intent
        trace["intent_from"] = "ellipsis (previous intent)"
    # anaphora: pronoun refers to the most recent crop / disease / pest; an unsure classifier follows the topic
    if ANAPHORA.search(text) and not ({"crop", "disease", "pest"} & set(new_slots)):
        for slot in ("disease", "pest", "crop", "scheme"):
            if slot in st.slots:
                trace["resolved"] = f"'{ANAPHORA.search(text).group(0)}' -> {st.slots[slot]['canonical']} ({slot})"
                break
        if trace["resolved"] and st.last_intent and nlu["confidence"] < 0.75 and not nlu.get("override") \
                and trace["intent_from"] == "classifier" and intent not in ("greeting", "thanks"):
            intent = st.last_intent
            trace["intent_from"] = "anaphora (topic continues)"
    # short follow-up the classifier calls out-of-scope while a topic is active ("eligibility kya hai?")
    if intent == "out_of_scope" and st.last_intent and st.slots and len(words) <= 6 and nlu["confidence"] < 0.8 \
            and trace["intent_from"] == "classifier":
        intent = st.last_intent
        trace["intent_from"] = "follow-up (topic continues)"
    # a new crop invalidates crop-specific slots - except for ellipsis ("aur chane me?" asks the same about another crop)
    if "crop" in new_slots and "crop" in st.slots and new_slots["crop"]["canonical"] != st.slots["crop"]["canonical"] \
            and not trace["intent_from"].startswith("ellipsis"):
        for slot in ("pest", "disease", "chemical", "variety"):
            st.slots.pop(slot, None)
    for slot, v in new_slots.items():
        st.slots[slot] = v
    for slot in st.slots:
        if slot not in new_slots:
            trace["carried"].append(slot)
    # clarification needed?
    for need in NEEDS.get(intent, []):
        if need not in st.slots:
            st.pending, st.pending_intent = need, intent
            trace["clarify"] = need
            break
    if intent not in ("greeting", "thanks", "out_of_scope"):
        st.last_intent = intent
    trace["intent"] = intent
    trace["slots"] = {k: v["canonical"] for k, v in st.slots.items()}
    return trace


def add_turn(st: State, role: str, text: str):
    st.history.append({"role": role, "text": text[:600]})
    st.history = st.history[-10:]
