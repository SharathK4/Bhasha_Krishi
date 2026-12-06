"""Faithfulness-constrained decoding and post-hoc verification.

Decoding-time constraints (Hugging Face LogitsProcessors, applied at every generation step)
  NumberTrieConstraint  every number the model writes must occur in the retrieved sources or the question.
                        A digit is only allowed if it extends a prefix of an allowed number (a trie walk over
                        the generated text), a number may only end when it is complete, and inside a citation
                        bracket only 1..N (N = number of sources) are allowed.
  StaticBias            (a) script guard: bans tokens of scripts the reply must not contain - CJK/Hangul/
                        Cyrillic/Arabic always, Indic scripts for English/Hinglish replies (small multilingual
                        LLMs otherwise drift into Chinese); (b) copy bias: a pointer-style logit bonus for tokens
                        that occur in the sources, favouring verbatim chemical names and doses over paraphrase.
  bad_words_ids         names of pesticides banned in India can never be generated.

Post-hoc verification (verify)
  Each generated bullet/sentence is scored against the source sentences: numbers must be attested,
  semantic support = multilingual-e5 cosine to the best source sentence, lexical support = content-word
  overlap. Unsupported sentences are dropped, missing citations are attached and wrong ones repaired.
"""
from __future__ import annotations

import regex as re
import numpy as np

NUM_RE = re.compile(r"\d+(?:[.,]\d+)*")
RUN_RE = re.compile(r"([0-9][0-9.,]*)$")
CITE_RE = re.compile(r"\s*\[(\d+)\]")
_HELPLINE_TEXT = re.compile(r"1800[\s-]*180[\s-]*1551|kisan\s+call\s+cent|किसान\s+कॉल\s+सेंटर", re.I)
HELPLINE_NUMBERS = {"1800", "180", "1551", "1800-180-1551", "14416", "112", "108"}


# ---------------------------------------------------------------------------------------------- numbers
def numbers_in(text: str, words: bool = False) -> set[str]:
    out = set()
    for m in NUM_RE.findall(text or ""):
        m = m.strip(".,")
        if not m:
            continue
        out.add(m)
        if "," in m:
            out.add(m.replace(",", ""))
        # 2.50 -> also 2.5 ; 1,00,000 Indian grouping -> 100000
        if "." in m:
            out.add(m.rstrip("0").rstrip(".") if m.rstrip("0").rstrip(".") else m)
    # individual digit groups too ("19:19:19", "18-46-0")
    for g in re.findall(r"\d+", text or ""):
        out.add(g)
    # words=True (sources only): numbers written as words ("three instalments", "teen baar", "तीन किस्तें") may be
    # written as digits. Without this the number trie pushes a model that wants to write "3" onto some other attested
    # number. Never applied to generated text, where "ek" is usually just the article "a".
    if words:
        for w in WORD_RE.findall((text or "").lower()):
            out.add(NUMBER_WORDS[w])
    return out


# "do" (two) is left out: in Hinglish it is far more often the verb "give".
NUMBER_WORDS = {
    "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "ten": "10", "eleven": "11", "twelve": "12", "twenty": "20", "thirty": "30", "fifty": "50", "hundred": "100",
    "ek": "1", "teen": "3", "char": "4", "chaar": "4", "paanch": "5", "panch": "5", "chhe": "6", "chah": "6", "saat": "7",
    "aath": "8", "nau": "9", "das": "10", "bees": "20", "pachaas": "50", "sau": "100",
    "एक": "1", "दो": "2", "तीन": "3", "चार": "4", "पांच": "5", "पाँच": "5", "छह": "6", "छः": "6", "सात": "7", "आठ": "8",
    "नौ": "9", "दस": "10", "बीस": "20", "पचास": "50", "सौ": "100",
}
WORD_RE = re.compile(r"(?<![\p{L}\p{M}])(" + "|".join(sorted(map(re.escape, NUMBER_WORDS), key=len, reverse=True)) + r")(?![\p{L}\p{M}])")


# ---------------------------------------------------------------------------------------------- vocab
def _bytes_to_unicode():
    bs = list(range(ord("!"), ord("~") + 1)) + list(range(ord("¡"), ord("¬") + 1)) + list(range(ord("®"), ord("ÿ") + 1))
    cs = bs[:]
    n = 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return dict(zip(bs, map(chr, cs)))


class VocabInfo:
    """Raw bytes / text of every token of a byte-level BPE vocabulary (Qwen) + script masks."""

    def __init__(self, tok, model_vocab: int):
        u2b = {v: k for k, v in _bytes_to_unicode().items()}
        n = len(tok)
        pieces = tok.convert_ids_to_tokens(list(range(n)))
        self.n = model_vocab
        self.raw: list[bytes] = []
        for p in pieces:
            try:
                self.raw.append(bytes(u2b[c] for c in p) if p else b"")
            except KeyError:
                self.raw.append(b"")  # special / added token
        self.raw += [b""] * (model_vocab - len(self.raw))
        self.text = [b.decode("utf-8", errors="ignore") for b in self.raw]
        self.special = set(tok.all_special_ids)
        ascii_digit = re.compile(r"[0-9]")
        self.digit_ids = [i for i, t in enumerate(self.text) if ascii_digit.search(t)]
        self.punct_ids = [i for i, t in enumerate(self.text) if t[:1] in ".," and not ascii_digit.search(t)]
        num = set(self.digit_ids) | set(self.punct_ids)
        self.terminator_ids = np.array([i for i in range(model_vocab) if i not in num], dtype=np.int64)
        self.masks = self._script_masks()

    def _script_masks(self):
        foreign = np.zeros(self.n, dtype=bool)     # CJK, Hangul, Kana, Cyrillic, Hebrew, Arabic, emoji, fullwidth
        indic = np.zeros(self.n, dtype=bool)       # any U+0800-U+0FFF character (Indic scripts, Thai, Tibetan)
        non_deva = np.zeros(self.n, dtype=bool)    # complete characters of Indic scripts other than Devanagari
        bad_digit = np.zeros(self.n, dtype=bool)   # non-ASCII decimal digits (०-९ etc.)
        nd = re.compile(r"\p{Nd}")
        for i, b in enumerate(self.raw):
            if not b or i in self.special:
                continue
            if any(0xD0 <= x <= 0xDF or 0xE3 <= x <= 0xED or x >= 0xF0 for x in b) or b"\xef\xbc" in b or b"\xef\xbd" in b:
                foreign[i] = True
            if 0xE0 in b:
                indic[i] = True
            t = self.text[i]
            if any("ঀ" <= c <= "࿿" for c in t):
                non_deva[i] = True
            if any(nd.match(c) and not ("0" <= c <= "9") for c in t):
                bad_digit[i] = True
        return {"foreign": foreign, "indic": indic, "non_deva": non_deva, "bad_digit": bad_digit}

    def decode(self, ids) -> str:
        return b"".join(self.raw[i] for i in ids if i < len(self.raw)).decode("utf-8", errors="ignore")


# ---------------------------------------------------------------------------------------------- processors
def make_processors(vi: VocabInfo, *, allowed_numbers: set[str], n_refs: int, prompt_len: int, reply_script: str,
                    copy_ids: set[int], copy_bonus: float = 1.0, device="cuda"):
    import torch
    from transformers import LogitsProcessor

    class StaticBias(LogitsProcessor):
        def __init__(self):
            bias = np.zeros(vi.n, dtype=np.float32)
            ban = vi.masks["foreign"] | vi.masks["bad_digit"]
            if reply_script == "Latn":
                ban |= vi.masks["indic"]
            elif reply_script == "Deva":
                ban |= vi.masks["non_deva"]
            for i in copy_ids:
                if i < vi.n and not vi.text[i].strip().isdigit():
                    bias[i] += copy_bonus
            bias[ban] = -np.inf
            self.bias = torch.tensor(bias, device=device)
            self.n_banned = int(ban.sum())

        def __call__(self, input_ids, scores):
            return scores + self.bias[: scores.shape[-1]].to(scores.dtype)

    class NumberTrieConstraint(LogitsProcessor):
        def __init__(self):
            self.allowed = {a for a in allowed_numbers if a} | HELPLINE_NUMBERS
            self.prefixes = {a[:k] for a in self.allowed for k in range(1, len(a) + 1)}
            self.cite = {str(k) for k in range(1, max(1, n_refs) + 1)}
            self.cite_prefixes = {a[:k] for a in self.cite for k in range(1, len(a) + 1)}
            self.term = torch.tensor(vi.terminator_ids, device=device)
            self.blocked = 0

        def _pref(self, s, c):
            return s in (self.cite_prefixes if c else self.prefixes)

        def _done(self, s, c):
            return s in (self.cite if c else self.allowed)

        def _ok(self, r: str, prev: str, t: str) -> bool:
            cur, pv, in_c = r, prev, prev == "["
            for ch in t:
                if "0" <= ch <= "9":
                    if not cur:
                        in_c = pv == "["
                    cur += ch
                    if not self._pref(cur, in_c):
                        return False
                elif ch in ".," and cur:
                    if self._pref(cur + ch, in_c):
                        cur += ch
                    else:
                        if not self._done(cur.rstrip(".,"), in_c):
                            return False
                        cur = ""
                else:
                    if cur:
                        if not self._done(cur.rstrip(".,"), in_c):
                            return False
                        cur = ""
                pv = ch
            return True

        def __call__(self, input_ids, scores):
            gen = input_ids[0, prompt_len:].tolist()
            tail = vi.decode(gen[-16:])
            m = RUN_RE.search(tail)
            r = m.group(1) if m else ""
            prev = tail[m.start() - 1] if m and m.start() > 0 else (tail[-1] if tail and not m else "")
            in_c = prev == "["
            cand = vi.digit_ids + (vi.punct_ids if r else [])
            ban = [i for i in cand if i < scores.shape[-1] and not self._ok(r, prev, vi.text[i])]
            top = int(scores[0].argmax())
            must_continue = bool(r) and not self._done(r.rstrip(".,"), in_c) and not self._done(r, in_c)
            if must_continue:
                scores[:, self.term[self.term < scores.shape[-1]]] = -float("inf")
            if ban:
                scores[:, ban] = -float("inf")
            # count only the steps where the constraint changed the model's choice
            if (top in ban) or (must_continue and top not in cand):
                self.blocked += 1
            return scores

    return StaticBias(), NumberTrieConstraint()


# ---------------------------------------------------------------------------------------------- verification
_SPLIT = re.compile(r"\n+|(?<=[.!?।])\s+(?=[\p{Lu}\p{Devanagari}\-•*])")
_WORD = re.compile(r"[\p{L}\p{M}]{3,}")
_STOP = set("""the and for with from that this are was were have has will can should into your you their them use used
using also may per acre litre liter water spray apply about after before then than when which what kare karein karen
aur mein liye kya hai hain ki ka ke ko se par bhi nahi hota hoti hote lekin agar""".split())


def _content(text: str) -> set[str]:
    return {w.lower() for w in _WORD.findall(text) if w.lower() not in _STOP}


# a sentence cannot end on these: "Quinalphos 25 EC @", "Mancozeb +", "... या"
_DANGLING = re.compile(r"(?:[@/+,:;&(]|\b(?:or|and|with|per|of|ya|aur|evam|tatha)|(?<!\p{L})(?:या|और|एवं|तथा|में|से|को|का|की|के|प्रति))\s*$", re.I)

_LATIN_ABBR = {"dr", "mr", "mrs", "ms", "no", "rs", "st", "vs", "approx", "etc", "govt", "dept", "max", "min", "qtl", "gm", "kg", "ml", "lit", "ltr"}


def _is_abbrev(tok: str) -> bool:
    """'मि.ली.', 'ग्रा.', 'w.p.', 'Dr.', 'Rs.': a dot inside the word, a known Latin abbreviation,
    or a Devanagari word of at most two letters (Hindi shortens units that way)."""
    core = tok.rstrip(".").strip("()[]\"'")
    if "." in core:
        return True
    if re.search(r"\p{Devanagari}", core):
        return len(re.findall(r"\p{L}", core)) <= 2
    return core.lower() in _LATIN_ABBR


def sentences(text: str) -> list[str]:
    """Split on line breaks and sentence ends, but never after an abbreviation such as 'मि.ली.' or 'कि.ग्रा.'
    (KCC answers write units that way; a cut there leaves '600 मि.ली.' standing as a sentence of its own)."""
    out = []
    for line in re.split(r"\n+", text.strip()):
        start = 0
        for m in _SPLIT.finditer(line):
            head = line[start:m.start()]
            words = head.split()
            if head.endswith(".") and words and _is_abbrev(words[-1]):
                continue
            out.append(head)
            start = m.end()
        out.append(line[start:])
    return [x.strip() for x in out if x.strip()]


def split_units(answer: str) -> list[str]:
    units = []
    for part in sentences(answer):
        p = part.strip().lstrip("-•* ").strip()
        if len(p) >= 3:
            units.append(p)
    return units


def verify(answer: str, contexts: list[dict], query: str, embedder=None, sem_floor: float = 0.78,
           extra_numbers: set[str] | None = None) -> dict:
    """Score every generated unit against the source sentences; drop unsupported ones, repair citations."""
    allowed = set(HELPLINE_NUMBERS) | numbers_in(query, words=True) | (extra_numbers or set())
    src_sents, src_ref = [], []
    for c in contexts:
        allowed |= numbers_in(c["text"], words=True)
        for s in sentences(c["text"]):
            if len(s.strip()) > 8:
                src_sents.append(s.strip())
                src_ref.append(c["ref"])
    units = split_units(answer)
    if not units:
        return {"units": [], "kept": [], "faithfulness": 0.0, "dropped": 0}
    clean = [CITE_RE.sub("", u).strip() for u in units]
    sims = None
    if embedder is not None and src_sents:
        uv = embedder.encode(clean, "query")
        sv = embedder.encode(src_sents, "query")
        sims = uv @ sv.T
    out = []
    for k, (u, cu) in enumerate(zip(units, clean)):
        refs = [int(x) for x in CITE_RE.findall(u)]
        nums = numbers_in(cu)
        bad_nums = sorted(n for n in nums if n not in allowed)
        if sims is not None:
            j = int(np.argmax(sims[k]))
            sem, best_ref = float(sims[k, j]), src_ref[j]
            ref_sim = {}
            for jj, r in enumerate(src_ref):
                ref_sim[r] = max(ref_sim.get(r, -1.0), float(sims[k, jj]))
        else:
            sem, best_ref, ref_sim = 0.0, (contexts[0]["ref"] if contexts else 1), {}
        cw = _content(cu)
        best_ctx = next((c for c in contexts if c["ref"] == best_ref), None)
        lex = len(cw & _content(best_ctx["text"])) / max(1, len(cw)) if best_ctx else 0.0
        support = max(min(1.0, max(0.0, (sem - 0.74) / 0.16)), lex)
        incomplete = bool(_DANGLING.search(cu))
        supported = not bad_nums and not incomplete and (sem >= sem_floor or lex >= 0.5)
        repaired = ""
        valid_refs = [r for r in refs if any(c["ref"] == r for c in contexts)]
        if supported and not valid_refs:
            valid_refs, repaired = [best_ref], "attached"
        elif supported and ref_sim and best_ref not in valid_refs and max(ref_sim.get(r, -1) for r in valid_refs) < sem - 0.06:
            valid_refs, repaired = [best_ref], "corrected"
        unit = {"text": cu, "refs": valid_refs, "semantic": round(sem, 3), "lexical": round(lex, 3),
                "support": round(support, 3), "bad_numbers": bad_nums, "kept": supported, "citation": repaired}
        if incomplete:
            unit["incomplete"] = True
        # KCC often holds the same advice under several calls: the model then repeats a sentence once per source.
        # A supported unit that says what an earlier kept unit said is merged into it (its citations are added there).
        if supported:
            for prev in out:
                if prev["kept"] and _same_advice(cw, prev["_cw"], nums, prev["_nums"]):
                    prev["refs"] += [r for r in valid_refs if r not in prev["refs"]]
                    unit.update(kept=False, duplicate_of=out.index(prev))
                    break
        unit["_cw"], unit["_nums"] = cw, nums
        out.append(unit)
    # "Call the Kisan Call Centre" is the prompt's fallback for when the sources do not answer, not advice from a source:
    # beside real advice it is filler and goes; as the only line it stays, without a citation.
    for u in out:
        u["_ref"] = bool(_HELPLINE_TEXT.search(u["text"])) and u["lexical"] < 0.5
    if any(u["kept"] and not u["_ref"] for u in out):
        for u in out:
            if u["_ref"] and u["kept"]:
                u.update(kept=False, referral=True)
    else:
        for u in out:
            if u["_ref"] and u["kept"]:
                u.update(refs=[], referral=True)
    for u in out:
        u.pop("_cw"), u.pop("_nums"), u.pop("_ref")
    kept = [u for u in out if u["kept"]]
    dups = sum(1 for u in out if "duplicate_of" in u)
    return {"units": out, "kept": kept, "faithfulness": round(float(np.mean([u["support"] for u in kept])) if kept else 0.0, 3),
            "dropped": len(out) - len(kept) - dups - sum(1 for u in out if u.get("referral") and not u["kept"]), "duplicates": dups,
            "referrals": sum(1 for u in out if u.get("referral") and not u["kept"])}


def _same_advice(a: set[str], b: set[str], na: set[str], nb: set[str]) -> bool:
    """Two units give the same advice when their content words overlap heavily and they quote the same numbers."""
    if not a or not b or na != nb:
        return False
    return len(a & b) / len(a | b) >= 0.7


def render(units: list[dict]) -> str:
    return "\n".join(f"- {u['text'].rstrip()} " + "".join(f"[{r}]" for r in u["refs"]) for u in units).strip()
