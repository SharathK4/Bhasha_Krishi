"""Add natural user phrasing for non-agronomy intents from Amazon MASSIVE v1.1 (CC BY 4.0).

KCC queries are written by call-centre agents, so they never contain "will it rain tomorrow?",
"aaj ki taaza khabar", or off-topic requests ("play a song"). MASSIVE gives real crowd-sourced
utterances in en-US and hi-IN for exactly these:
    weather_query -> weather        news_query -> news        general_greet -> greeting
    every other intent (alarm, music, cooking, transport, ...) -> out_of_scope
Hindi utterances are romanised with our Dakshina transliterator, i.e. the same script
unification the live pipeline applies to Devanagari input.
"""
from __future__ import annotations

import json
import random
import sys
import tarfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.config import CACHE_DIR, RAW_DIR  # noqa: E402
from bhasha.text import translit  # noqa: E402
from bhasha.text.normalize import normalize, tokenize  # noqa: E402

OUT = CACHE_DIR / "kcc"
OUT.mkdir(parents=True, exist_ok=True)
MAP = {"weather_query": "weather", "news_query": "news", "general_greet": "greeting"}
OOS_PER_LOCALE = {"train": 2500, "dev": 300, "test": 500}


def romanise(text: str) -> str:
    toks = [t for t in tokenize(normalize(text))]
    words = translit.romanize_tokens([t.text for t in toks], [t.script for t in toks])
    return " ".join(w for w, t in zip(words, toks) if t.kind != "punct")


def main():
    rows = {"train": [], "dev": [], "test": []}
    with tarfile.open(RAW_DIR / "massive.tar.gz") as tar:
        for loc in ("en-US", "hi-IN"):
            f = tar.extractfile(f"1.1/data/{loc}.jsonl")
            data = [json.loads(l) for l in f.read().decode("utf-8").splitlines() if l.strip()]
            rng = random.Random(3)
            rng.shuffle(data)
            oos_n = Counter()
            for d in data:
                part = d["partition"]
                if part not in rows:
                    continue
                intent = MAP.get(d["intent"])
                if intent is None:
                    if oos_n[part] >= OOS_PER_LOCALE[part]:
                        continue
                    oos_n[part] += 1
                    intent = "out_of_scope"
                text = normalize(d["utt"]) if loc == "en-US" else romanise(d["utt"])
                rows[part].append({"text": text, "intent": intent, "count": 1, "source": f"massive-{loc}",
                                   "massive_intent": d["intent"], "orig": d["utt"]})
    for part, rs in rows.items():
        with open(OUT / f"massive_{part}.jsonl", "w", encoding="utf-8") as f:
            for r in rs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(part, len(rs), Counter(r["intent"] for r in rs))
    print("examples:", [r["text"] for r in rows["train"] if r["source"] == "massive-hi-IN"][:8])


if __name__ == "__main__":
    main()
