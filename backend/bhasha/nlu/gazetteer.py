"""Ontology gazetteer: longest-match + fuzzy + pattern tagging of agricultural entities.

Used three ways:
  1. silver annotation of real KCC queries for NER training (training/prepare_kcc.py)
  2. as a feature / fallback for the statistical NER models at inference time
  3. entity canonicalisation (surface form -> ontology concept id)

Entity types: CROP, PEST, DISEASE, SYMPTOM, FERTILIZER, CHEMICAL, SEASON, LOCATION,
plus pattern types DOSAGE and VARIETY.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from functools import lru_cache

import regex as re
from rapidfuzz import fuzz, process

from ..config import GAZ_DIR, KB_DIR, ONTOLOGY_DIR
from ..text.normalize import Token, normalize, tokenize

TYPE_PRIORITY = {"SCHEME": 0, "CHEMICAL": 1, "PEST": 2, "DISEASE": 3, "CROP": 4, "FERTILIZER": 5, "SYMPTOM": 6,
                 "SEASON": 7, "VARIETY": 8, "DOSAGE": 9, "LOCATION": 10}
SCHEME_ALIAS_SKIP = {"kcc", "credit card", "insurance claim", "soil test", "soil testing", "solar yojana", "pension yojana",
                     "organic farming scheme", "online bechna", "fpo", "natural farming", "crop loan", "crop insurance"}
FUZZY_TYPES = {"CHEMICAL", "PEST", "DISEASE", "CROP", "FERTILIZER"}

# District names that are also everyday Hindi/Hinglish/English words. They are tagged as LOCATION
# only next to a location cue ("gaya district", "jila puri") or when the dialogue expects a location.
AMBIGUOUS_PLACES = {
    "gaya", "agar", "banda", "guna", "panna", "mandi", "dhar", "puri", "una", "kheda", "dang", "mau", "pali",
    "sidhi", "erode", "mon", "tapi", "sagar", "anand", "krishna", "kota", "durg", "seoni", "salem", "hassan",
    "bhind", "rewa", "datia", "jind", "tonk", "baran", "bundi", "churu", "nuh", "kolar", "theni", "karur", "udupi",
    "kangra", "solan", "chamba", "kullu", "leh", "kargil", "bijapur", "aurangabad", "bilaspur", "hamirpur", "pratapgarh",
    "balrampur", "raigarh", "raigad", "surat", "patan", "narmada", "dhamtari", "nagaon", "mandla", "dindori", "harda",
    "katni", "umaria", "rajgarh", "ratlam", "betul", "vidisha", "sehore", "raisen", "dewas", "shajapur", "jhabua",
    "bhopal", "indore", "ujjain", "gwalior", "morena", "shivpuri", "sheopur", "ashoknagar", "tikamgarh", "chhatarpur",
    "damoh", "satna", "sidhi", "singrauli", "shahdol", "anuppur", "jabalpur", "narsinghpur", "chhindwara", "balaghat",
    "khandwa", "khargone", "barwani", "burhanpur", "alirajpur", "neemuch", "mandsaur", "nagpur", "pune", "mysore",
}
AMBIGUOUS_ALWAYS = {"gaya", "agar", "banda", "guna", "panna", "mandi", "dhar", "puri", "una", "kheda", "dang", "mau",
                    "pali", "sidhi", "erode", "mon", "tapi", "sagar", "anand", "krishna", "kota", "salem", "hassan",
                    "tonk", "baran", "nuh", "leh", "rewa", "durg", "jind", "patan", "surat", "harda", "katni"}
LOC_CUES_BEFORE = {"district", "dist", "jila", "zila", "jilla", "zilla", "in", "from", "at", "near", "village", "gaon",
                   "gram", "tehsil", "block", "taluka", "taluk", "mandal", "city", "shahar", "state", "pradesh"}
LOC_CUES_AFTER = {"district", "dist", "jila", "zila", "jilla", "zilla", "se", "me", "mein", "mai", "mandi", "market",
                  "tehsil", "block", "taluka", "city", "shahar"}

# Hinglish/English function words that must never be fuzzy-matched onto an entity.
STOP = set("""
a an the is are was were be been am i me my we our you your he she it its they them their this that these those
what which who whom whose when where why how much many more most some any all no not nor only own same so than too
very can will just should now about above after again against below between both down during each few from further
here into off once out over then there through under until up while with would could also please plz pls sir madam
ji hai hain ho hoga hogi hona tha thi the kya kyu kyun kaise kaisa kaisi kab kahan kaha kitna kitni kitne kaun konsa
kon mera meri mere hamara hamari tum aap apna apni apne ka ki ke ko se me mein mai par pe aur ya bhi nahi nhi na mat
raha rahi rahe karna karo kare karu karun kar kiya kiye diya liye liya chahiye chahie dena dijiye batao bataye bataiye
batayein jankari jaankari information info about regarding asking asked farmer kisan bhai sahab sahib madam namaste
ram dhanyavad thanks thank hello hi ok okay yes haan han nhi hm hmm good bad want need tell know give get got take
spray sprays dose dosage control manage management problem issue attack crop crops field khet plant plants leaf leaves
time days day week month year acre acres hectare bigha kg gram litre liter water paani pani rate price bhav bhaav
seed seeds beej variety kism kisam fertilizer khad medicine dawa dawai dava insect keeda kida rog bimari disease pest
""".split())

_DOSAGE_RE = re.compile(r"""
    (?P<q>\d+(?:\.\d+)?(?:\s*(?:-|to|se)\s*\d+(?:\.\d+)?)?)\s*
    (?P<u>ml|mls|gm|gms|g|gram|grams|kg|kgs|kilo|ltr|lit|l|litre|liter|litres|liters|qtl|quintal|tablet|packet|pkt)\b\s*
    (?:/|per|prati|par|pr|in|@)?\s*
    (?P<d>litre|liter|ltr|lit|l|acre|acres|ha|hectare|hectares|bigha|kanal|tank|pump|drum|plant|tree|kg|quintal|qtl|
       \d+\s*(?:litre|liter|ltr|l)\s*(?:water|pani|paani)?)?\b
""", re.VERBOSE | re.IGNORECASE)
_VARIETY_PREFIX = {"pusa", "hd", "pbw", "dbw", "wh", "raj", "co", "mtu", "ir", "pr", "ns", "jk", "kcp", "gw", "lok", "hi",
                   "bpt", "rnr", "swarna", "jgl", "pa", "arize", "dhm", "pac", "jkrh", "kh", "hw", "uas", "pkv", "jl",
                   "tg", "gg", "gjg", "rvg", "ics", "pkm", "arka", "vnr", "nh", "dcm", "rch", "jkch", "mrc", "ankur",
                   "pioneer", "nk", "dekalb", "dkc", "p", "hqpm", "pkvi", "bg", "rb", "ks", "ct", "cr", "bpt", "ptb",
                   "jaya", "sahbhagi", "dhan", "ipa", "jg", "rsg", "gnp", "tmv", "kdm", "gpbd", "jl", "kalyan", "sonalika",
                   "lal", "rajendra", "narendra", "ndr", "brg", "pau", "pbn", "rh", "rgn", "bio", "pkrh", "csr", "bbsr"}
_CODE_NOT_VARIETY = {"ph", "covid", "rs", "no", "sno", "id", "mob", "ac", "dc", "am", "pm", "kg", "mg", "zn", "cu", "fe"}


@dataclass
class Span:
    start: int                 # token index (inclusive)
    end: int                   # token index (exclusive)
    text: str
    type: str
    id: str = ""
    canonical: str = ""
    method: str = "exact"      # exact | fuzzy | pattern | model
    score: float = 1.0
    char_start: int = 0
    char_end: int = 0
    meta: dict = field(default_factory=dict)

    def as_dict(self):
        return asdict(self)


class Gazetteer:
    def __init__(self, path=ONTOLOGY_DIR / "ontology.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        self.meta = data["meta"]
        schemes = KB_DIR / "schemes.json"
        if schemes.exists():  # government scheme names become a SCHEME entity type
            for sc in json.loads(schemes.read_text(encoding="utf-8"))["schemes"]:
                al = sorted({normalize(a) for a in sc["aliases"] + [sc["name"].split(" (")[0]]} - SCHEME_ALIAS_SKIP)
                data["entries"].append({"id": sc["id"], "type": "SCHEME", "canonical": sc["name"], "aliases": al,
                                        "meta": {"level": sc["level"]}, "attestation": {}})
        self.entries = {e["id"]: e for e in data["entries"]}
        self.index: dict[tuple, list] = {}
        self.max_n = 1
        for e in data["entries"]:
            att = e.get("attestation", {})
            for a in e["aliases"]:
                toks = tuple(t.text for t in tokenize(normalize(a)) if t.kind != "punct")
                if not toks or (len(toks) == 1 and len(toks[0]) <= 2):
                    continue
                self.index.setdefault(toks, []).append((e["id"], e["type"], att.get(a, 0)))
                self.max_n = max(self.max_n, len(toks))
        for k, cands in self.index.items():  # best candidate first: attestation, then type priority
            cands.sort(key=lambda c: (-c[2], TYPE_PRIORITY.get(c[1], 9)))
        self.fuzzy_keys = sorted({" ".join(k) for k, c in self.index.items()
                                  if any(t in FUZZY_TYPES for _, t, _ in c) and len(" ".join(k)) >= 5
                                  and re.fullmatch(r"[a-z][a-z \-]+", " ".join(k))})
        self.fuzzy_1 = [k for k in self.fuzzy_keys if " " not in k]
        self.fuzzy_2 = [k for k in self.fuzzy_keys if k.count(" ") == 1]
        uni = GAZ_DIR / "kcc_unigrams.json"
        self.known_words = set()
        if uni.exists():  # frequent real words in KCC that are not entity aliases -> never fuzzy-matched
            counts = json.loads(uni.read_text(encoding="utf-8"))
            single = {k[0] for k in self.index if len(k) == 1}
            self.known_words = {w for w, c in counts.items() if c >= 40 and w not in single}

    # ------------------------------------------------------------------ helpers
    def entry(self, eid: str) -> dict | None:
        return self.entries.get(eid)

    def _span(self, toks: list[Token], i: int, j: int, cand, method="exact", score=1.0) -> Span:
        eid, etype, _ = cand
        e = self.entries[eid]
        return Span(i, j, " ".join(t.text for t in toks[i:j]), etype, eid, e["canonical"], method, score,
                    toks[i].start, toks[j - 1].end, {k: v for k, v in e.get("meta", {}).items()
                                                     if k in ("banned_in_india", "level", "state", "class", "sci", "kcc")})

    def _loc_ok(self, words: list[str], i: int, j: int, expect: set[str]) -> bool:
        w = " ".join(words[i:j])
        if w not in AMBIGUOUS_PLACES:
            return True
        if "LOCATION" in expect and len(words) <= 4:
            return True
        before = words[i - 1] if i > 0 else ""
        after = words[j] if j < len(words) else ""
        if before in LOC_CUES_BEFORE or after in LOC_CUES_AFTER - ({"mandi"} if w == "mandi" else set()):
            return w not in AMBIGUOUS_ALWAYS or before in LOC_CUES_BEFORE - {"in", "at", "from"} or \
                after in {"district", "dist", "jila", "zila", "jilla", "zilla"}
        return False

    # ------------------------------------------------------------------ main entry point
    def tag(self, toks: list[Token] | str, expect: set[str] | None = None, fuzzy: bool = True,
            alt_words: list[str] | None = None) -> list[Span]:
        """Tag a token list. ``alt_words`` (same length) gives a second surface per token - e.g. the
        romanised form of a Devanagari token - which is also looked up."""
        if isinstance(toks, str):
            toks = tokenize(normalize(toks))
        expect = expect or set()
        words = [t.text.lower() for t in toks]
        taken = [False] * len(toks)
        spans: list[Span] = []

        # 1) patterns: dosage, NPK grades, variety codes
        text = " ".join(words)
        offs, pos = [], 0
        for w in words:
            offs.append(pos); pos += len(w) + 1
        for m in _DOSAGE_RE.finditer(text):
            if not m.group("d") and m.group("u").lower() in ("l", "g", "kg", "kgs", "ltr", "lit", "qtl", "quintal"):
                continue  # bare "2 kg" is a quantity, not a dosage
            i = next((k for k, o in enumerate(offs) if o >= m.start()), None)
            j = next((k for k, o in enumerate(offs) if o >= m.end()), len(words))
            if i is None or i >= j or any(taken[i:j]):
                continue
            spans.append(Span(i, j, " ".join(words[i:j]), "DOSAGE", "", m.group(0).strip(), "pattern", 1.0,
                              toks[i].start, toks[j - 1].end))
            for k in range(i, j):
                taken[k] = True
        for i, t in enumerate(toks):
            if taken[i]:
                continue
            if t.kind == "npk":
                spans.append(Span(i, i + 1, t.text, "FERTILIZER", "fertilizer:npk", f"npk {t.text}", "pattern",
                                  1.0, t.start, t.end, {"grade": t.text}))
                taken[i] = True
            elif t.kind == "code":
                letters = re.match(r"[a-z]+", t.text)
                pre = letters.group(0) if letters else ""
                ctx = {words[i - 1] if i else "", words[i + 1] if i + 1 < len(words) else ""}
                if pre and pre not in _CODE_NOT_VARIETY and (pre in _VARIETY_PREFIX or ctx & {
                        "variety", "varieties", "kism", "kisam", "kisma", "beej", "seed", "seeds", "hybrid", "kisme"}):
                    spans.append(Span(i, i + 1, t.text, "VARIETY", "", t.text.upper(), "pattern", 1.0, t.start, t.end))
                    taken[i] = True

        # 2) longest exact match over both surfaces
        surfaces = [words] + ([[w.lower() for w in alt_words]] if alt_words and len(alt_words) == len(words) else [])
        i = 0
        while i < len(words):
            if taken[i]:
                i += 1; continue
            hit = None
            for L in range(min(self.max_n, len(words) - i), 0, -1):
                if any(taken[i:i + L]):
                    continue
                for surf in surfaces:
                    key = tuple(surf[i:i + L])
                    cands = self.index.get(key)
                    if not cands:
                        continue
                    if L == 1 and key[0] in STOP and not any(c[1] in ("CROP",) for c in cands):
                        continue
                    for c in cands:
                        if c[1] == "LOCATION" and not self._loc_ok(surf, i, i + L, expect):
                            continue
                        hit = (L, c); break
                    if hit:
                        break
                if hit:
                    break
            if hit:
                L, c = hit
                spans.append(self._span(toks, i, i + L, c))
                for k in range(i, i + L):
                    taken[k] = True
                i += L
            else:
                i += 1

        # 3) fuzzy match of misspellings on the remaining tokens (Latin script only)
        if fuzzy:
            for i in range(len(words)):
                if taken[i]:
                    continue
                # two-token window first ("stem borar" -> "stem borer")
                if i + 1 < len(words) and not taken[i + 1] and toks[i].kind == toks[i + 1].kind == "word":
                    two = words[i] + " " + words[i + 1]
                    if re.fullmatch(r"[a-z]+ [a-z]+", two) and not (words[i] in STOP and words[i + 1] in STOP):
                        m = process.extractOne(two, self.fuzzy_2, scorer=fuzz.ratio, score_cutoff=88)
                        if m and m[0][0] == two[0]:
                            c = next(c for c in self.index[tuple(m[0].split())] if c[1] in FUZZY_TYPES)
                            spans.append(self._span(toks, i, i + 2, c, "fuzzy", m[1] / 100))
                            taken[i] = taken[i + 1] = True
                            continue
                w = words[i]
                if toks[i].kind != "word" or len(w) < 5 or w in STOP or w in self.known_words or not w.isascii():
                    continue
                m = process.extractOne(w, self.fuzzy_1, scorer=fuzz.ratio, score_cutoff=86 if len(w) >= 8 else 89)
                if m and m[0][0] == w[0] and abs(len(m[0]) - len(w)) <= 2:
                    c = next(c for c in self.index[(m[0],)] if c[1] in FUZZY_TYPES)
                    spans.append(self._span(toks, i, i + 1, c, "fuzzy", m[1] / 100))
                    taken[i] = True

        spans.sort(key=lambda s: s.start)
        return spans

    # ------------------------------------------------------------------ canonicalisation of free spans
    @lru_cache(maxsize=20_000)
    def canonicalize(self, surface: str, etype: str = "") -> tuple[str, str, str, float]:
        """Map a surface string (e.g. a span predicted by the neural NER) to (id, canonical, method, score)."""
        key = tuple(t.text for t in tokenize(normalize(surface)) if t.kind != "punct")
        cands = self.index.get(key, [])
        if etype:
            typed = [c for c in cands if c[1] == etype]
            cands = typed or cands
        if cands:
            e = self.entries[cands[0][0]]
            return e["id"], e["canonical"], "exact", 1.0
        s = " ".join(key)
        pool = [k for k in self.fuzzy_keys if not etype or any(c[1] == etype for c in self.index[tuple(k.split())])]
        if s and pool:
            m = process.extractOne(s, pool, scorer=fuzz.WRatio, score_cutoff=86)
            if m:
                c = self.index[tuple(m[0].split())][0]
                e = self.entries[c[0]]
                return e["id"], e["canonical"], "fuzzy", m[1] / 100
        return "", surface, "unresolved", 0.0


_G: Gazetteer | None = None


def get() -> Gazetteer:
    global _G
    if _G is None:
        _G = Gazetteer()
    return _G
