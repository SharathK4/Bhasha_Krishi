"""Live mandi (APMC market) prices from the Agmarknet daily-price resource on data.gov.in.

The open API is slow and rate-limited, so calls use a short timeout, results are cached for six hours,
and the chatbot falls back to MSP + official links (e-NAM / Agmarknet) when the service does not answer.
"""
from __future__ import annotations

import threading
import time

import requests

from ..config import DATA_GOV_KEY

RESOURCE = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"
COMMODITY = {
    "wheat": "Wheat", "rice": "Paddy(Dhan)(Common)", "maize": "Maize", "mustard": "Mustard", "chickpea": "Bengal Gram(Gram)(Whole)",
    "pigeon pea": "Arhar (Tur/Red Gram)(Whole)", "green gram": "Green Gram (Moong)(Whole)", "black gram": "Black Gram (Urd Beans)(Whole)",
    "lentil": "Lentil (Masur)(Whole)", "soybean": "Soyabean", "groundnut": "Groundnut", "cotton": "Cotton", "tomato": "Tomato",
    "onion": "Onion", "potato": "Potato", "brinjal": "Brinjal", "cauliflower": "Cauliflower", "cabbage": "Cabbage",
    "okra": "Bhindi(Ladies Finger)", "chilli": "Green Chilli", "garlic": "Garlic", "ginger": "Ginger(Green)", "banana": "Banana",
    "apple": "Apple", "mango": "Mango", "pomegranate": "Pomegranate", "grape": "Grapes", "citrus": "Orange", "papaya": "Papaya",
    "guava": "Guava", "bottle gourd": "Bottle gourd", "cucumber": "Cucumbar(Kheera)", "pumpkin": "Pumpkin", "pea": "Peas Wet",
    "carrot": "Carrot", "radish": "Raddish", "turmeric": "Turmeric", "cumin": "Cumin Seed(Jeera)", "coriander": "Coriander(Leaves)",
    "pearl millet": "Bajra(Pearl Millet/Cumbu)", "sorghum": "Jowar(Sorghum)", "finger millet": "Ragi (Finger Millet)",
    "barley": "Barley (Jau)", "sesame": "Sesamum(Sesame,Gingelly,Til)", "castor": "Castor Seed", "sugarcane": "Sugarcane",
    "watermelon": "Water Melon", "lemon": "Lemon", "coconut": "Coconut",
}
_CACHE: dict = {}
_LOCK = threading.Lock()


def prices(crop: str, state: str = "", district: str = "", timeout: float = 7.0) -> dict:
    com = COMMODITY.get(crop.lower())
    if not com:
        return {"ok": False, "reason": "unsupported commodity", "commodity": crop}
    key = (com, state.lower(), district.lower())
    with _LOCK:
        if key in _CACHE and time.time() - _CACHE[key][0] < 6 * 3600:
            return _CACHE[key][1]
    params = {"api-key": DATA_GOV_KEY, "format": "json", "limit": 10, "filters[commodity]": com}
    if state:
        params["filters[state.keyword]"] = state.title()
    if district:
        params["filters[district]"] = district.title()
    try:
        r = requests.get(RESOURCE, params=params, timeout=timeout)
        recs = r.json().get("records", [])
    except Exception as e:  # timeouts are common on the public endpoint
        return {"ok": False, "reason": f"Agmarknet API unavailable ({type(e).__name__})", "commodity": com}
    rows = [{"market": x.get("market"), "district": x.get("district"), "state": x.get("state"), "variety": x.get("variety"),
             "date": x.get("arrival_date"), "min": _num(x.get("min_price")), "max": _num(x.get("max_price")),
             "modal": _num(x.get("modal_price"))} for x in recs]
    res = {"ok": bool(rows), "commodity": com, "rows": rows, "fetched_at": time.strftime("%Y-%m-%d %H:%M"),
           "source": "Agmarknet daily prices via data.gov.in", "source_url": "https://www.data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi"}
    if not rows:
        res["reason"] = "no arrivals reported today for this filter"
    with _LOCK:
        _CACHE[key] = (time.time(), res)
    return res


def _num(x):
    try:
        return float(x)
    except Exception:
        return None
