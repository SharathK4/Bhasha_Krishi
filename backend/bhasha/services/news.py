"""Current agriculture news headlines (Google News RSS search, India edition; Hindi or English).

Only headline, publisher, date and link are shown (no article text is reproduced). Results are cached
for 30 minutes. The query is built from the user's entities (scheme / crop / state) so that
"PM-KISAN latest news" returns scheme-specific headlines.
"""
from __future__ import annotations

import time
import urllib.parse

import feedparser
import requests

_CACHE: dict = {}
UA = {"User-Agent": "Mozilla/5.0 (BhashaKrishi academic project)"}


def headlines(topic: str = "", lang: str = "en", k: int = 6, days: int = 14) -> dict:
    q = topic.strip() or "farmers agriculture India"
    if "farm" not in q.lower() and "kisan" not in q.lower() and "agri" not in q.lower():
        q += " farmers"
    q += f" when:{days}d"
    hl, ceid = ("hi", "IN:hi") if lang.startswith("hi") else ("en-IN", "IN:en")
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl={hl}&gl=IN&ceid={ceid}"
    key = (url, k)
    if key in _CACHE and time.time() - _CACHE[key][0] < 1800:
        return _CACHE[key][1]
    try:
        raw = requests.get(url, headers=UA, timeout=8).content
        feed = feedparser.parse(raw)
    except Exception as e:
        return {"ok": False, "reason": type(e).__name__, "items": []}
    items = []
    for en in feed.entries[: k * 2]:
        title = en.get("title", "")
        src = en.get("source", {}).get("title", "") if isinstance(en.get("source"), dict) else ""
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        items.append({"title": title, "source": src, "published": en.get("published", ""), "link": en.get("link", "")})
        if len(items) >= k:
            break
    res = {"ok": bool(items), "query": q, "items": items, "fetched_at": time.strftime("%Y-%m-%d %H:%M"),
           "source": "Google News RSS (India edition)"}
    _CACHE[key] = (time.time(), res)
    return res
