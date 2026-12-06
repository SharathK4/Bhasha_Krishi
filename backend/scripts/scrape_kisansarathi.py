"""Scrape the public Kisan Sarathi (ICAR + Digital India Corporation) scheme listing, 'Powered by myScheme'.
Server-rendered HTML; we keep name, state/ministry, description, tags, and the official myScheme link."""
import re, html, json, time, sys
import requests
import os
OUT = os.path.join(os.environ.get("BK_ARTIFACTS", "C:/tmp/bhasha_krishi"), "raw", "schemes", "kisansarathi_schemes.json")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
BASE = "https://kisansarathi.in/mysceme.php"
UA = {"User-Agent": "Mozilla/5.0 (academic research; BhashaKrishi student project)"}
card_re = re.compile(r"<div class='mb-3 shadow p-3 border rounded bg-light'>(.*?)View More", re.S)
def clean(s):
    s = re.sub(r"<[^>]+>", " ", s); s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()
def parse(h):
    out = []
    for c in card_re.findall(h):
        name = re.search(r"<div class='h6 font-weight-bold'[^>]*>(.*?)</div>", c, re.S)
        state = re.search(r"<div class='p text-secondary mb-2'>(.*?)</div>", c, re.S)
        desc = re.search(r"<div class='p' style='line-height: normal;''>(.*?)</div>", c, re.S)
        tags = re.findall(r"<div class='border-success[^>]*>(.*?)</div>", c, re.S)
        link = re.search(r"href='(https://www\.myscheme\.gov\.in/schemes/[^']+)'", c)
        out.append({"name": clean(name.group(1)) if name else "", "level": clean(state.group(1)) if state else "",
                    "description": clean(desc.group(1)) if desc else "", "tags": [clean(t) for t in tags],
                    "url": link.group(1) if link else ""})
    return out
results, seen = [], set()
for tag in ["Farmer", "Agriculture", "Farming", "Crop Insurance", "Horticulture", "Irrigation", "Subsidy", "Animal Husbandry", "Fisheries", "Organic Farming"]:
    page = 0
    while True:
        try:
            r = requests.get(BASE, params={"tag": tag, "page": page}, headers=UA, timeout=30)
        except Exception as e:
            print("ERR", tag, page, e); time.sleep(3); continue
        items = parse(r.text)
        total = re.search(r"Total Schemes Available:\s*(\d+)", r.text)
        new = 0
        for it in items:
            key = (it["name"], it["level"])
            if key not in seen and it["name"]:
                seen.add(key); it["source_tag"] = tag; results.append(it); new += 1
        print(f"tag={tag} page={page} items={len(items)} new={new} total={total.group(1) if total else '?'}", flush=True)
        n_total = int(total.group(1)) if total else 0
        if not items or page + 10 >= n_total or page > 1200: break
        page += 10; time.sleep(0.4)
    json.dump(results, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(results, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("SAVED", len(results))
