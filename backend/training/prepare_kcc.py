"""Prepare the Kisan Call Centre (KCC) logs for intent classification, NER and retrieval.

Input (real, public, Government of India data released on data.gov.in and mirrored on HF):
  * Omegaindebt/Kisan_Call_Centre_Transcripts  - 1,000,000 query/answer records (2009-2024)
  * skylord/kcc-sample-110k                    -   109,500 records (2009-2025)

Outputs (backend/data + C:/tmp/bhasha_krishi/cache):
  * intent_{train,dev,test}.jsonl  agent-assigned QueryType mapped onto 11 chatbot intents
  * ner_{train,dev,test}.jsonl     silver BIO tags from the ontology gazetteer
  * kb_kcc.jsonl                   answer passages for retrieval (stale weather/price answers removed)
  * retrieval_eval.jsonl           held-out real queries whose own answer is in the KB (Recall@k / MRR)
  * kcc_stats.json                 corpus statistics shown on the website
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
import regex as re

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.config import CACHE_DIR, EVAL_DIR, KB_DIR, RAW_DIR  # noqa: E402
from bhasha.nlu.gazetteer import Gazetteer  # noqa: E402
from bhasha.text.normalize import normalize, tokenize  # noqa: E402
from bhasha.text.script import dominant_script  # noqa: E402

OUT = CACHE_DIR / "kcc"
OUT.mkdir(parents=True, exist_ok=True)

INTENT_MAP = {
    "weather": "weather",
    "plant protection": "pest_disease", "disease management": "pest_disease", "disease": "pest_disease",
    "disease reporting": "pest_disease",
    "nutrient management": "nutrient_fertilizer", "fertilizer use and availability": "nutrient_fertilizer",
    "government schemes": "govt_scheme", "crop insurance": "govt_scheme", "credit": "govt_scheme", "loans": "govt_scheme",
    "soil health card": "soil_testing", "soil testing": "soil_testing",
    "market information": "market_price",
    "varieties": "varieties_seeds", "varities": "varieties_seeds", "seeds": "varieties_seeds",
    "seeds and planting material": "varieties_seeds",
    "weed management": "weed_management",
    "cultural practices": "cultural_practice", "field preparation": "cultural_practice",
    "sowing time and weather": "cultural_practice", "water management": "cultural_practice",
    "water management, micro irrigation": "cultural_practice", "nursery management": "cultural_practice",
    "vegetative propagation and tissue culture": "cultural_practice", "cultivation conditions": "cultural_practice",
    "agriculture mechanization": "mechanization",
    "dairy production": "animal_husbandry", "animal production (piggery, goatery, sheep farming etc.)": "animal_husbandry",
    "animal breeding": "animal_husbandry", "animal nutrition": "animal_husbandry", "poultry": "animal_husbandry",
    "cattle shed planning and management": "animal_husbandry", "artificial insemination": "animal_husbandry",
    "fishery nutrition": "animal_husbandry", "tank, pond and reservoir management": "animal_husbandry",
}
# Answers to these intents are time-specific (forecasts, daily mandi prices) -> served by live APIs, not the KB
STALE_INTENTS = {"weather", "market_price"}

JUNK_Q = re.compile(r"""^(?:[\W\d_]*|na|nil|none|test(?:ing)?(?:\s+call)?|blank(?:\s+call)?|missed(?:\s+call)?(?:\s+by\s+farmer)?|
    call\s+(?:cut|drop(?:ped)?|disconnect(?:ed)?)|other\s+state\s+call|no\s+(?:response|voice)|wrong\s+(?:call|number)|
    silent\s+call|farmer\s+(?:disconnected|cut)\s+the\s+call|ask(?:ed|ing)?\s+about\s+general\s+information|general\s+information|
    general\s+query|no\s+query|other)$""", re.X)
JUNK_Q_ANY = re.compile(r"\b(?:sms|activation|deactivation|deactivate|activate|mkisan|m-kisan|unsubscribe|stop\s+sms|registration\s+(?:in|for|of)\s+(?:kcc|kisan\s+call)|register(?:ed)?\s+(?:name|number|mobile)|transfer(?:red)?\s+to|call\s+back|callback|thanks?\s+for\s+calling)\b")
JUNK_A = re.compile(r"(?:give\s+info|info(?:rmation)?\s+given|information\s+provided|all\s+information|thanks?\s+for\s+calling|"
                    r"call\s+again|dobara\s+call|technical\s+(?:problem|issue)|registered|registration\s+(?:done|completed)|"
                    r"sms|activated|deactivated|other\s+state|call\s+(?:cut|disconnect)|transferred)", re.I)


def norm_label(x) -> str:
    return re.sub(r"\s+", " ", str(x or "")).strip().lower()


def answer_ok(a: str) -> bool:
    if not a or len(a) < 30:
        return False
    if a.count("?") > 0.08 * len(a):          # encoding-damaged Indic text shows up as ????
        return False
    if JUNK_A.search(a) and len(a) < 120:
        return False
    return len(a.split()) >= 5


def main():
    t0 = time.time()
    cols = ["StateName", "DistrictName", "Crop", "Category", "QueryType", "QueryText", "KccAns", "CreatedOn", "year"]
    a = pd.read_parquet(RAW_DIR / "kcc" / "data" / "train-00000-of-00001.parquet", columns=cols)
    b = pd.read_parquet(RAW_DIR / "kcc110k" / "data" / "train-00000-of-00001.parquet", columns=cols + ["KccAns_eng"])
    a["src"], b["src"] = "kcc1m", "kcc110k"
    df = pd.concat([a, b], ignore_index=True)
    n_raw = len(df)
    df["q"] = df.QueryText.fillna("").astype(str).map(normalize)
    df["ans"] = df.KccAns.fillna("").astype(str).str.strip()
    if "KccAns_eng" in df:  # use the English translation when the answer itself is unusable
        eng = df.KccAns_eng.fillna("").astype(str).str.strip()
        bad = ~df.ans.map(answer_ok) & eng.map(answer_ok)
        df.loc[bad, "ans"] = eng[bad]
    df["label"] = df.QueryType.map(norm_label)
    df["intent"] = df.label.map(INTENT_MAP)
    print(f"loaded {n_raw:,} rows {time.time() - t0:.0f}s", flush=True)

    # ---------------- junk filtering
    ntok = df.q.str.split().str.len().fillna(0)
    junk = df.q.map(lambda s: bool(JUNK_Q.match(s)) or bool(JUNK_Q_ANY.search(s))) | (ntok < 2)
    stats = {"raw_records": n_raw, "junk_queries_removed": int(junk.sum())}
    df = df[~junk].copy()

    # ---------------- intent dataset (unique query text; majority label per text)
    lab = df[df.intent.notna()]
    grp = lab.groupby("q").intent.agg(lambda s: Counter(s).most_common(1)[0][0])
    cnt = lab.groupby("q").size()
    uq = pd.DataFrame({"text": grp.index, "intent": grp.values, "count": cnt.loc[grp.index].values})
    stats["labelled_records"] = int(len(lab))
    stats["unique_labelled_queries"] = int(len(uq))
    stats["intent_unique_distribution"] = uq.intent.value_counts().to_dict()
    # split by unique text -> no leakage; then cap the head classes for a balanced training set
    rng = random.Random(13)
    rows = uq.sample(frac=1.0, random_state=13).to_dict("records")
    by_int = defaultdict(list)
    for r in rows:
        by_int[r["intent"]].append(r)
    train, dev, test = [], [], []
    for it, rs in by_int.items():
        n = len(rs)
        n_test = min(1500, max(50, int(0.1 * n)))
        n_dev = min(800, max(30, int(0.05 * n)))
        test += rs[:n_test]
        dev += rs[n_test:n_test + n_dev]
        train += rs[n_test + n_dev:][:25000]
    for name, part in (("train", train), ("dev", dev), ("test", test)):
        rng.shuffle(part)
        with open(OUT / f"intent_{name}.jsonl", "w", encoding="utf-8") as f:
            for r in part:
                f.write(json.dumps({"text": r["text"], "intent": r["intent"], "count": int(r["count"]), "source": "kcc"}, ensure_ascii=False) + "\n")
    stats["intent_split_sizes"] = {"train": len(train), "dev": len(dev), "test": len(test)}
    print("intent splits", stats["intent_split_sizes"], f"{time.time() - t0:.0f}s", flush=True)

    # ---------------- silver NER on unique queries (gazetteer), same split membership as intents
    gaz = Gazetteer()
    split_of = {r["text"]: "train" for r in train}
    split_of.update({r["text"]: "dev" for r in dev})
    split_of.update({r["text"]: "test" for r in test})
    ner_out = {k: open(OUT / f"ner_{k}.jsonl", "w", encoding="utf-8") for k in ("train", "dev", "test")}
    ent_counter = Counter()
    n_with_ent = 0
    for k, (text, sp) in enumerate(split_of.items()):
        toks = [t for t in tokenize(text) if t.kind != "punct"]
        if not toks or len(toks) > 60:
            continue
        spans = gaz.tag(toks)
        tags = ["O"] * len(toks)
        for s in spans:
            tags[s.start] = f"B-{s.type}"
            for j in range(s.start + 1, s.end):
                tags[j] = f"I-{s.type}"
            ent_counter[s.type] += 1
        n_with_ent += bool(spans)
        ner_out[sp].write(json.dumps({"tokens": [t.text for t in toks], "tags": tags,
                                      "ids": [s.id for s in spans], "methods": [s.method for s in spans]}, ensure_ascii=False) + "\n")
        if k % 50000 == 0:
            print(f"  ner {k:,}/{len(split_of):,} {time.time() - t0:.0f}s", flush=True)
    for f in ner_out.values():
        f.close()
    stats["ner_sentences"] = len(split_of)
    stats["ner_sentences_with_entities"] = n_with_ent
    stats["ner_entity_counts"] = dict(ent_counter)

    # ---------------- knowledge-base passages from real answers
    kb = df[~df.intent.isin(STALE_INTENTS)].copy()
    kb = kb[kb.ans.map(answer_ok)]
    kb["ascript"] = kb.ans.map(dominant_script)
    kb = kb[kb.ascript.isin(["Latn", "Deva"])]
    kb["akey"] = kb.ans.map(lambda s: hashlib.md5(normalize(s)[:400].encode()).hexdigest())
    kb["year"] = pd.to_numeric(kb.year, errors="coerce").fillna(0).astype(int)
    kb = kb.sort_values("year", ascending=False)
    # one passage per (query, answer); count how many times the same answer was given (expert consensus)
    support = kb.groupby("akey").size()
    kb = kb.drop_duplicates(subset=["q", "akey"]).drop_duplicates(subset=["akey"])
    kb["support"] = kb.akey.map(support).astype(int)
    kb = kb[kb.year >= 2012]
    # keep the most useful 160k: recent, supported, informative
    kb["score"] = (kb.year - 2012) * 0.15 + kb.support.clip(upper=20) * 0.25 + kb.ans.str.len().clip(upper=400) / 400
    kb = kb.sort_values("score", ascending=False).head(160_000)
    kb_rows = []
    for r in kb.itertuples(index=False):
        kb_rows.append({
            "id": f"kcc:{r.akey[:12]}", "source": "KCC", "query": r.QueryText.strip(), "answer": r.ans,
            "crop": "" if str(r.Crop) in ("nan", "Others", "0") else str(r.Crop), "state": str(r.StateName).title(),
            "district": str(r.DistrictName).title(), "year": int(r.year), "query_type": str(r.QueryType).strip(),
            "intent": r.intent if isinstance(r.intent, str) else "", "support": int(r.support), "script": r.ascript,
        })
    # held-out retrieval evaluation: 2,000 real KB entries whose query is removed from the index-time text
    rng2 = random.Random(5)
    cand = [r for r in kb_rows if r["intent"] in ("pest_disease", "nutrient_fertilizer", "varieties_seeds", "weed_management",
                                                  "cultural_practice", "govt_scheme") and len(r["query"].split()) >= 4
            and r["script"] == "Latn"]
    rng2.shuffle(cand)
    evalq = cand[:2000]
    with open(EVAL_DIR / "retrieval_eval.jsonl", "w", encoding="utf-8") as f:
        for r in evalq:
            f.write(json.dumps({"query": r["query"], "gold_id": r["id"], "intent": r["intent"], "crop": r["crop"]}, ensure_ascii=False) + "\n")
    with open(OUT / "kb_kcc.jsonl", "w", encoding="utf-8") as f:
        for r in kb_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    stats["kb_passages"] = len(kb_rows)
    stats["kb_scripts"] = dict(Counter(r["script"] for r in kb_rows))
    stats["kb_years"] = dict(sorted(Counter(r["year"] for r in kb_rows).items()))
    stats["states_covered"] = int(df.StateName.nunique())
    stats["districts_covered"] = int(df.DistrictName.nunique())
    stats["crops_covered"] = int(df.Crop.nunique())
    stats["year_range"] = [int(pd.to_numeric(df.year, errors="coerce").min()), int(pd.to_numeric(df.year, errors="coerce").max())]
    stats["minutes"] = (time.time() - t0) / 60
    (KB_DIR / "kcc_stats.json").write_text(json.dumps(stats, indent=1, default=int), encoding="utf-8")
    print(json.dumps(stats, indent=1, default=int))


if __name__ == "__main__":
    main()
