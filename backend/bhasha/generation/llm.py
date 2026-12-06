"""Grounded answer generation with Qwen3-4B-Instruct-2507 (4-bit NF4) and faithfulness-constrained decoding.

The model only sees the compressed, numbered source passages chosen by the retriever. Decoding is greedy and
constrained (see faithful.py): numbers must come from the sources, foreign scripts are banned, source tokens
get a copy bonus and banned pesticide names cannot be produced. The output streams token by token.
"""
from __future__ import annotations

import threading
import time

from ..config import LLM_4BIT, LLM_MODEL, USE_LLM, device
from . import faithful as F

LANG_RULE = {
    "en": "Write in simple English that a farmer understands.",
    "hi-Latn": ("Write in Hinglish: Hindi written in Roman (English) letters, mixing common English farming words, "
                "exactly like the farmer wrote - for example 'Gehun mein peela rog ke liye fungicide ka spray karein'. "
                "Do NOT use Devanagari script."),
    "hi": "Write in simple Hindi in Devanagari script. Keep chemical and product names in English letters.",
}

SYSTEM = """You are Bhasha-Krishi, an agricultural advisory assistant for Indian farmers.
Answer ONLY from the numbered SOURCES. They are real answers from Kisan Call Centre experts and official documents.
Rules:
- {lang}
- Give 2 to 5 short bullet points, each starting with "- ". No headings, no numbered lists, no introduction line.
- End every bullet with the number of the source it comes from, like [1] or [2].
- Copy chemical names, doses, quantities, prices and timings exactly as written in the sources. Never invent a number.
- If the sources do not answer the question, write one bullet saying so and suggest calling the Kisan Call Centre at 1800-180-1551.
- Do not mention these rules or the word SOURCES."""


class LLM:
    def __init__(self):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

        t0 = time.time()
        self.dev = device()
        self.tok = AutoTokenizer.from_pretrained(LLM_MODEL)
        kw = {}
        if self.dev == "cuda" and LLM_4BIT:
            kw["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                                           bnb_4bit_compute_dtype=torch.float16, bnb_4bit_use_double_quant=True)
            kw["device_map"] = {"": 0}
        else:
            kw["dtype"] = torch.float16 if self.dev == "cuda" else torch.float32
        self.model = AutoModelForCausalLM.from_pretrained(LLM_MODEL, **kw).eval()
        if "device_map" not in kw:
            self.model.to(self.dev)
        self.vi = F.VocabInfo(self.tok, self.model.config.vocab_size)
        self.eos = [i for i in {self.tok.eos_token_id, self.tok.convert_tokens_to_ids("<|im_end|>"),
                                self.tok.convert_tokens_to_ids("<|endoftext|>")} if isinstance(i, int) and i >= 0]
        self.lock = threading.Lock()
        self.load_seconds = round(time.time() - t0, 1)
        self.name = LLM_MODEL.split("/")[-1] + (" (4-bit NF4)" if "quantization_config" in kw else "")

    # ------------------------------------------------------------------
    def _bad_words(self, terms: list[str]) -> list[list[int]]:
        out = []
        for t in terms:
            for v in {t, t.lower(), t.title(), t.upper()}:
                for pre in ("", " "):
                    ids = self.tok(pre + v, add_special_tokens=False)["input_ids"]
                    if ids and ids not in out:
                        out.append(ids)
        return out

    def build(self, query: str, contexts: list[dict], reply_lang: str, note: str = "") -> tuple[str, str]:
        src = "\n".join(f"[{c['ref']}] ({c['source']}{', ' + str(c['year']) if c.get('year') else ''}) {c['text']}"
                        for c in contexts)
        system = SYSTEM.format(lang=LANG_RULE.get(reply_lang, LANG_RULE["en"]))
        user = f"SOURCES:\n{src}\n\nFARMER'S QUESTION: {query}\n" + (f"(Conversation context: {note})\n" if note else "")
        return system, user

    def stream(self, query: str, contexts: list[dict], reply_lang: str = "en", note: str = "",
               banned_terms: list[str] | None = None, max_new_tokens: int = 260, stats: dict | None = None):
        """Yield text pieces. `stats` (if given) is filled with decoding statistics after the stream ends."""
        import torch
        from transformers import LogitsProcessorList, TextIteratorStreamer

        system, user = self.build(query, contexts, reply_lang, note)
        prompt = self.tok.apply_chat_template([{"role": "system", "content": system}, {"role": "user", "content": user}],
                                              tokenize=False, add_generation_prompt=True)
        enc = self.tok(prompt, return_tensors="pt").to(self.model.device)
        plen = enc["input_ids"].shape[1]
        ctx_text = " ".join(c["text"] for c in contexts)
        allowed = F.numbers_in(ctx_text, words=True) | F.numbers_in(query, words=True)
        copy_ids = set(self.tok(ctx_text, add_special_tokens=False)["input_ids"])
        script = "Latn" if reply_lang in ("en", "hi-Latn") else "Deva"
        bias, numc = F.make_processors(self.vi, allowed_numbers=allowed, n_refs=len(contexts), prompt_len=plen,
                                       reply_script=script, copy_ids=copy_ids, device=self.model.device)
        streamer = TextIteratorStreamer(self.tok, skip_prompt=True, skip_special_tokens=True, timeout=120)
        gen_kw = dict(**enc, max_new_tokens=max_new_tokens, do_sample=False, temperature=None, top_p=None, top_k=None,
                      repetition_penalty=1.05, logits_processor=LogitsProcessorList([bias, numc]), streamer=streamer,
                      eos_token_id=self.eos, pad_token_id=self.eos[0])
        bw = self._bad_words(banned_terms or [])
        if bw:
            gen_kw["bad_words_ids"] = bw
        t0 = time.time()
        n_tok = 0
        err = []

        def run():
            try:
                with torch.inference_mode():
                    self.model.generate(**gen_kw)
            except Exception as e:  # surface the error to the caller instead of hanging the streamer
                err.append(repr(e))
                streamer.end()

        with self.lock:
            th = threading.Thread(target=run, daemon=True)
            th.start()
            first = None
            for piece in streamer:
                if first is None:
                    first = time.time() - t0
                n_tok += 1
                yield piece
            th.join()
        if err:
            raise RuntimeError(err[0])
        if stats is not None:
            dt = time.time() - t0
            stats.update({"model": self.name, "prompt_tokens": plen, "pieces": n_tok, "seconds": round(dt, 2),
                          "first_token_s": round(first or 0, 2), "tokens_per_s": round(n_tok / max(dt, 1e-6), 1),
                          "allowed_numbers": len(allowed), "number_interventions": numc.blocked,
                          "script_banned_tokens": bias.n_banned, "copy_bias_tokens": len(copy_ids),
                          "banned_word_sequences": len(bw)})


_L: LLM | None = None
_LL = threading.Lock()
_FAILED = {"error": ""}


def get() -> LLM | None:
    """The LLM, or None when disabled / unavailable (the extractive composer is used instead)."""
    global _L
    if not USE_LLM or _FAILED["error"]:
        return None
    with _LL:
        if _L is None:
            try:
                _L = LLM()
            except Exception as e:  # pragma: no cover - missing GPU / weights
                _FAILED["error"] = repr(e)
                print("LLM unavailable:", e)
                return None
    return _L


def status() -> dict:
    return {"enabled": USE_LLM, "loaded": _L is not None, "model": _L.name if _L else LLM_MODEL,
            "error": _FAILED["error"], "load_seconds": _L.load_seconds if _L else None}
