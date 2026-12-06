"""Scrape the public PlantVillage (Penn State) crop disease library.

For each crop page (https://plantvillage.psu.edu/topics/<crop>/infos) we extract every disease /
pest entry: common name, pathogen, category, symptoms, cause, comments, management and one
reference image with its photographer credit and Creative Commons licence (shown in the UI).
These are the authoritative descriptions for the very dataset our image model is trained on.
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.config import KB_DIR, RAW_DIR  # noqa: E402

SLUGS = ["tomato", "potato", "corn-maize", "grape", "apple", "pepper-bell", "peach", "cherry-including-sour", "cherry",
         "strawberry", "squash", "orange", "soybean", "blueberry", "raspberry", "rice", "wheat", "cotton", "sugarcane",
         "chili-pepper", "onion", "okra", "eggplant", "mango", "banana", "chickpea-gram", "chickpea", "groundnut-peanut",
         "peanut", "cabbage", "cauliflower", "cucumber", "pigeon-pea", "sorghum", "pearl-millet", "papaya", "guava",
         "citrus", "lemon", "pomegranate", "garlic", "mustard", "lentil", "mung-bean", "cowpea", "pumpkin", "watermelon"]
UA = {"User-Agent": "Mozilla/5.0 (academic research; BhashaKrishi student project)"}
OUT_RAW = RAW_DIR / "pv_library"


def clean(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def parse(page: str, slug: str):
    entries = []
    # split on disease headings; category headers precede groups
    parts = re.split(r'(<div id="disease-[^"]+"[^>]*>\s*<h4>Category\s*:\s*[^<]+</h4></div>)', page)
    category = ""
    for part in parts:
        mcat = re.search(r"<h4>Category\s*:\s*([^<]+)</h4>", part)
        if mcat and part.strip().startswith("<div id=\"disease-"):
            category = clean(mcat.group(1))
            continue
        for m in re.finditer(r"<h4>\s*([^<]+?)\s*<span[^>]*>(.*?)</span>\s*</h4>(.*?)(?=<h4>|$)", part, re.S):
            name, pathogen, body = clean(m.group(1)), clean(m.group(2)), m.group(3)
            sec = {k: clean(x.group(1)) if (x := re.search(rf'<div class="{k}">(.*?)</div>', body, re.S)) else ""
                   for k in ("symptoms", "cause", "comments")}
            mm = re.search(r'<div class="management"><h5>Management</h5>(.*?)</div>', body, re.S)
            img = re.search(r'<a href="(https://plantvillage-production-new[^"]+)" title="([^"]*)"[^>]*data-description="([^"]*)"', body, re.S)
            if not sec["symptoms"] and not mm:
                continue
            credit, lic = "", ""
            if img:
                desc = html.unescape(img.group(3)).splitlines()
                credit = desc[0].strip() if desc else ""
                lic = " ".join(d.strip() for d in desc[1:3] if "icens" in d or "Attribution" in d or "Creative" in d)
            entries.append({
                "crop_slug": slug, "name": name, "pathogen": pathogen, "category": category,
                "symptoms": sec["symptoms"], "cause": sec["cause"], "comments": sec["comments"],
                "management": clean(mm.group(1)) if mm else "",
                "image": img.group(1) if img else "", "image_caption": clean(img.group(2)) if img else "",
                "image_credit": credit, "image_license": lic,
                "source_url": f"https://plantvillage.psu.edu/topics/{slug}/infos",
            })
    return entries


def main():
    OUT_RAW.mkdir(parents=True, exist_ok=True)
    allent = []
    for slug in SLUGS:
        try:
            r = requests.get(f"https://plantvillage.psu.edu/topics/{slug}/infos", headers=UA, timeout=40)
        except Exception as e:
            print("ERR", slug, e); continue
        if r.status_code != 200 or len(r.text) < 5000:
            print("skip", slug, r.status_code); continue
        (OUT_RAW / f"{slug}.html").write_text(r.text, encoding="utf-8")
        ents = parse(r.text, slug)
        print(f"{slug}: {len(ents)} entries", flush=True)
        allent += ents
        time.sleep(0.8)
    (KB_DIR / "plantvillage_library.json").write_text(json.dumps(allent, ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved", len(allent))


if __name__ == "__main__":
    main()
