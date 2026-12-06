"""Build the multilingual agricultural ontology used for NER gazetteers and entity canonicalisation.

Sources
  * ontology_seeds.py   curated canonical concepts + Hindi/Hinglish aliases
  * KCC taxonomy        crop labels from the Kisan Call Centre logs ("Pigeon pea (red gram/arhar/tur)")
  * KCC corpus mining   misspelt variants actually typed by KCC agents ("imidachloprid", "thirps"),
                        clustered onto canonical names with fuzzy string similarity
  * Wikidata (CC0)      crop names in 10 Indian languages (hi, mr, bn, gu, pa, or, ta, te, kn, ml)
  * KCC State/District  location gazetteer
Every alias carries an attestation count: how often it occurs in 300k real KCC queries.
"""
from __future__ import annotations

import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
import requests
from rapidfuzz import fuzz, process

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.config import ONTOLOGY_DIR, RAW_DIR  # noqa: E402
from bhasha.text.normalize import normalize, words  # noqa: E402
import ontology_seeds as S  # noqa: E402

INDIC_LANGS = ["hi", "mr", "bn", "gu", "pa", "or", "ta", "te", "kn", "ml"]
UA = {"User-Agent": "BhashaKrishi-StudentProject/0.1 (academic NLP course project)"}


def parse_block(block: str, etype: str):
    out = []
    for line in block.strip().splitlines():
        parts = [p.strip() for p in line.split("|")]
        if not parts or not parts[0]:
            continue
        canon = parts[0].lower()
        aliases = [a.strip().lower() for a in parts[1].split(",")] if len(parts) > 1 and parts[1] else []
        meta = {}
        if len(parts) > 2 and parts[2]:
            for kv in parts[2].split(";"):
                if "=" in kv:
                    k, v = kv.split("=", 1)
                    meta[k.strip()] = v.strip()
                elif kv.strip():
                    meta["note"] = kv.strip()
        out.append({"id": f"{etype.lower()}:{re.sub(r'[^a-z0-9]+', '_', canon).strip('_')}", "type": etype,
                    "canonical": canon, "aliases": sorted(set(a for a in aliases + [canon] if a)), "meta": meta,
                    "alias_sources": {}, "labels": {}})
    return out


_WD_CACHE = None


def wd_get(s, params):
    """GET the Wikidata API with an on-disk cache and polite retry/backoff (429/5xx)."""
    global _WD_CACHE
    import hashlib
    from bhasha.config import CACHE_DIR
    if _WD_CACHE is None:
        _WD_CACHE = CACHE_DIR / "wikidata"; _WD_CACHE.mkdir(parents=True, exist_ok=True)
    key = hashlib.md5(json.dumps(params, sort_keys=True).encode()).hexdigest()
    f = _WD_CACHE / f"{key}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    for attempt in range(6):
        try:
            r = s.get("https://www.wikidata.org/w/api.php", params=params, timeout=30)
            if r.status_code == 200:
                data = r.json()
                f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                time.sleep(0.25)
                return data
            wait = float(r.headers.get("Retry-After", 2 ** attempt))
        except Exception:
            wait = 2 ** attempt
        time.sleep(min(wait, 30))
    print("  wikidata FAILED", params.get("search") or params.get("ids"), flush=True)
    return {}


def wikidata_labels(entries):
    """Fetch Indic-language labels/aliases for crops from Wikidata (search by scientific + English name)."""
    s = requests.Session(); s.headers.update(UA)
    for e in entries:
        terms = [t for t in [e["meta"].get("sci", "").split("(")[0].strip(), e["canonical"]] if t and "spp" not in t]
        qids = []
        for t in terms:
            r = wd_get(s, {"action": "wbsearchentities", "search": t, "language": "en", "format": "json", "limit": 3, "type": "item"})
            for hit in r.get("search", []):
                d = (hit.get("description") or "").lower()
                if any(w in d for w in ("species", "plant", "crop", "cultivar", "grain", "legume", "vegetable", "fruit",
                                        "herb", "tree", "grass", "spice", "millet", "cereal", "pulse", "fibre", "fiber", "seed", "bean", "melon", "gourd", "food")):
                    qids.append(hit["id"]); break
        if not qids:
            continue
        r = wd_get(s, {"action": "wbgetentities", "ids": "|".join(dict.fromkeys(qids)), "props": "labels|aliases",
                       "languages": "|".join(["en"] + INDIC_LANGS), "format": "json"})
        labels = defaultdict(set)
        for ent in r.get("entities", {}).values():
            for lang, lab in ent.get("labels", {}).items():
                labels[lang].add(lab["value"].strip())
            for lang, als in ent.get("aliases", {}).items():
                for a in als:
                    labels[lang].add(a["value"].strip())
        e["meta"]["wikidata"] = ",".join(dict.fromkeys(qids))
        for lang in INDIC_LANGS:
            vals = sorted(v for v in labels.get(lang, []) if 1 < len(v) <= 30 and not re.search(r"[A-Za-z0-9()]", v))
            if vals:
                e["labels"][lang] = vals
                for v in vals:
                    a = normalize(v)
                    if a not in e["aliases"]:
                        e["aliases"].append(a)
                        e["alias_sources"][a] = f"wikidata:{lang}"
        print(f"  wikidata {e['canonical']}: {qids} langs={list(e['labels'])}", flush=True)


STRIP_TOKENS = {"in", "of", "on", "or", "and", "ka", "ki", "ke", "me", "se", "to", "for", "w", "b", "g", "gm", "gr", "kg",
                "ml", "l", "ec", "sl", "wp", "wg", "sc", "sp", "sg", "zc", "s", "od", "ew", "cs"}
# Mined variants rejected on manual review: real words / place names that only look like misspellings
MINED_BLACKLIST = {"kathua", "jhona", "khira", "khair", "yellow in", "yellow", "black root", "karte", "ka rate", "forest",
                   "need based", "boll worm", "leaf eating catterpillar", "leaf eating caterpiller", "leaf eating caterpilar",
                   "shoot borer", "shootborer", "shoot borar", "larval"}


def clean_mined_variants(entries):
    """Strip function words / formulation codes glued onto mined n-grams ("leaf folder in" -> "leaf folder",
    "dimethoate ec" -> "dimethoate"), drop reviewed false friends and variants owned by another concept."""
    owners = defaultdict(set)
    for e in entries:
        for a in e["aliases"]:
            if not e["alias_sources"].get(a, "").startswith("kcc-mined"):
                owners[a].add(e["id"])
    kept = dropped = 0
    for e in entries:
        for a in list(e["aliases"]):
            src = e["alias_sources"].get(a, "")
            if not src.startswith("kcc-mined"):
                continue
            e["aliases"].remove(a); e["alias_sources"].pop(a)
            toks = a.split()
            while toks and toks[-1] in STRIP_TOKENS:
                toks.pop()
            while toks and toks[0] in STRIP_TOKENS:
                toks.pop(0)
            new = " ".join(toks)
            if (a in MINED_BLACKLIST or new in MINED_BLACKLIST or len(new) < 4 or new in e["aliases"]
                    or (owners.get(new) and e["id"] not in owners[new])):
                dropped += 1
                continue
            e["aliases"].append(new); e["alias_sources"][new] = src; kept += 1
    print(f"mined variants after cleaning: kept {kept}, dropped {dropped}", flush=True)


def drop_shared_wikidata_aliases(entries):
    """A Wikidata label attached to two different concepts (e.g. a genus-level Brassica name reached
    from both 'cabbage' and 'mustard') is ambiguous: drop it from every concept it was added to."""
    owners = defaultdict(set)
    for e in entries:
        for a in e["aliases"]:
            owners[a].add(e["id"])
    dropped = 0
    for e in entries:
        for a in list(e["aliases"]):
            if e["alias_sources"].get(a, "").startswith("wikidata:") and len(owners[a]) > 1:
                e["aliases"].remove(a)
                e["alias_sources"].pop(a, None)
                for lang, vals in list(e["labels"].items()):
                    e["labels"][lang] = [v for v in vals if normalize(v) != a]
                dropped += 1
    print(f"dropped {dropped} ambiguous wikidata aliases", flush=True)


def main():
    t0 = time.time()
    entries = []
    for block, et in [(S.CROPS, "CROP"), (S.PESTS, "PEST"), (S.DISEASES, "DISEASE"), (S.SYMPTOMS, "SYMPTOM"),
                      (S.FERTILIZERS, "FERTILIZER"), (S.CHEMICALS, "CHEMICAL"), (S.SEASONS, "SEASON"), (S.INDIAN_STATES, "LOCATION")]:
        entries += parse_block(block, et)
    banned = {}
    for line in S.BANNED.strip().splitlines():
        name, why = [p.strip() for p in line.split("|", 1)]
        banned[name.lower()] = why
    for e in entries:
        if e["type"] == "CHEMICAL":
            hit = banned.get(e["canonical"]) or next((banned[a] for a in e["aliases"] if a in banned), None)
            if hit:
                e["meta"]["banned_in_india"] = hit
        if e["type"] == "LOCATION":
            e["meta"]["level"] = "state"

    kcc = pd.read_parquet(RAW_DIR / "kcc" / "data" / "train-00000-of-00001.parquet",
                          columns=["QueryText", "KccAns", "Crop", "StateName", "DistrictName", "QueryType"])

    # ---- KCC crop taxonomy aliases
    crop_by_kcc = {e["meta"].get("kcc", "").lower(): e for e in entries if e["type"] == "CROP"}
    for label in kcc.Crop.dropna().unique():
        e = crop_by_kcc.get(str(label).lower())
        if not e:
            continue
        for part in re.split(r"[()/,]", str(label)):
            a = normalize(part)
            if 2 < len(a) < 30 and not a.isdigit() and a not in e["aliases"]:
                e["aliases"].append(a); e["alias_sources"][a] = "kcc-taxonomy"

    # ---- districts from KCC (location gazetteer, level=district)
    stop = {"other", "others", "na", "none", "city", "rural", "urban", "north", "south", "east", "west", "central"}
    state_ids = {e["canonical"]: e["id"] for e in entries if e["type"] == "LOCATION"}
    seen = set()
    for st, di in kcc[["StateName", "DistrictName"]].dropna().drop_duplicates().itertuples(index=False):
        d = normalize(str(di)); s = normalize(str(st))
        if len(d) < 4 or d in stop or d.isdigit() or d in seen:
            continue
        seen.add(d)
        entries.append({"id": f"location:{re.sub(r'[^a-z0-9]+', '_', d)}", "type": "LOCATION", "canonical": d,
                        "aliases": [d], "meta": {"level": "district", "state": s, "state_id": state_ids.get(s, "")},
                        "alias_sources": {d: "kcc-district"}, "labels": {}})

    # ---- mine misspelt variants from KCC and attach to canonical concepts
    sample = kcc.sample(300_000, random_state=7)
    q_norm = [normalize(x) for x in sample.QueryText.fillna("").astype(str)]
    a_norm = [normalize(x) for x in sample.KccAns.fillna("").astype(str)]
    ngram = Counter()
    for text in q_norm + a_norm[:150_000]:
        toks = [t for t in re.findall(r"[a-zऀ-ॿ][a-z0-9\-ऀ-ॿ]*", text)]
        for n in (1, 2, 3):
            for i in range(len(toks) - n + 1):
                ngram[" ".join(toks[i:i + n])] += 1
    print("ngrams counted", len(ngram), f"{time.time() - t0:.0f}s", flush=True)

    for etype, min_count, cutoff in (("CHEMICAL", 15, 86), ("PEST", 12, 88), ("DISEASE", 12, 88)):
        pool = [e for e in entries if e["type"] == etype]
        alias_to_e = {a: e for e in pool for a in e["aliases"] if len(a) >= 5 and re.match(r"^[a-z][a-z \-]+$", a)}
        keys = list(alias_to_e)
        cands = [g for g, c in ngram.items() if c >= min_count and 5 <= len(g) <= 30 and re.match(r"^[a-z][a-z \-]+$", g)]
        added = 0
        for g in cands:
            if g in alias_to_e:
                continue
            hit = process.extractOne(g, keys, scorer=fuzz.ratio, score_cutoff=cutoff)
            if hit:
                e = alias_to_e[hit[0]]
                # avoid attaching a different real word: require same first letter and similar length
                if g[0] == hit[0][0] and abs(len(g) - len(hit[0])) <= 3 and g not in e["aliases"]:
                    e["aliases"].append(g); e["alias_sources"][g] = f"kcc-mined(~{hit[0]},{int(hit[1])})"; added += 1
        print(f"{etype}: +{added} mined variants", flush=True)
    clean_mined_variants(entries)

    # ---- Wikidata Indic labels for crops
    wikidata_labels([e for e in entries if e["type"] == "CROP"])
    drop_shared_wikidata_aliases(entries)

    # ---- unigram frequencies of real KCC text (used to stop fuzzy matching of ordinary words)
    from bhasha.config import GAZ_DIR
    uni = {g: c for g, c in ngram.items() if " " not in g and c >= 5 and g.isascii()}
    (GAZ_DIR / "kcc_unigrams.json").write_text(json.dumps(uni), encoding="utf-8")

    # ---- attestation counts
    for e in entries:
        e["attestation"] = {a: int(ngram.get(a, 0)) for a in e["aliases"]}
        e["kcc_mentions"] = int(sum(e["attestation"].values()))
    by_type = Counter(e["type"] for e in entries)
    n_alias = sum(len(e["aliases"]) for e in entries)
    meta = {"built": time.strftime("%Y-%m-%d %H:%M"), "concepts": len(entries), "aliases": n_alias, "by_type": by_type,
            "languages_with_labels": sorted({l for e in entries for l in e["labels"]}), "minutes": (time.time() - t0) / 60}
    ONTOLOGY_DIR.mkdir(parents=True, exist_ok=True)
    (ONTOLOGY_DIR / "ontology.json").write_text(json.dumps({"meta": meta, "entries": entries}, ensure_ascii=False, indent=0), encoding="utf-8")
    print(json.dumps(meta, indent=1, default=str))


if __name__ == "__main__":
    main()
