"""Minimum Support Price lookup over data/kb/msp.json (CCEA decisions as reported by DD News / AIR)."""
from __future__ import annotations

import json
from functools import lru_cache

from ..config import KB_DIR

# ontology canonical crop -> MSP key(s)
CANON_TO_KEY = {"rice": ["paddy", "paddy_grade_a"], "sorghum": ["jowar"], "pearl millet": ["bajra"], "finger millet": ["ragi"],
                "maize": ["maize"], "pigeon pea": ["tur"], "green gram": ["moong"], "black gram": ["urad"], "groundnut": ["groundnut"],
                "sunflower": ["sunflower"], "soybean": ["soybean"], "sesame": ["sesamum"], "niger": ["nigerseed"],
                "cotton": ["cotton", "cotton_long"], "wheat": ["wheat"], "barley": ["barley"], "chickpea": ["gram"],
                "lentil": ["masur"], "mustard": ["mustard"], "safflower": ["safflower"]}


@lru_cache(maxsize=1)
def table() -> dict:
    return json.loads((KB_DIR / "msp.json").read_text(encoding="utf-8"))


def lookup(crop_canonical: str) -> list[dict]:
    """Return the latest MSP rows for a crop (current season first, previous season for comparison)."""
    keys = CANON_TO_KEY.get(crop_canonical.lower())
    if not keys:
        return []
    out = []
    seasons = table()["seasons"]
    for s in seasons[:2]:  # latest kharif + latest rabi
        for c in s["crops"]:
            if c["key"] in keys:
                prev_season = next((p for p in seasons[2:] if p["season"].split()[0] == s["season"].split()[0]), None)
                out.append({**c, "season": s["season"], "decision_date": s["decision_date"], "sources": s["sources"],
                            "prev_season": prev_season["season"] if prev_season else ""})
    return out


def all_current() -> list[dict]:
    return [{"season": s["season"], "decision_date": s["decision_date"], "crops": s["crops"], "sources": s["sources"]}
            for s in table()["seasons"][:2]]
