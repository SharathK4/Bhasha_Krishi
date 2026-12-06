"""Live weather + agro-meteorological advisories (Open-Meteo, free, no key; data from national weather services).

Weather answers in the KCC logs are stale by definition, so weather questions are answered from a live
7-day forecast for the farmer's district, followed by rule-based farm advisories of the kind issued in
IMD/ICAR Agromet Advisory Bulletins (spray timing, irrigation, frost and heat stress).
"""
from __future__ import annotations

import time
from functools import lru_cache

import requests as httpx

UA = {"User-Agent": "BhashaKrishi/1.0 (academic project)"}
WMO = {0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "rime fog", 51: "light drizzle",
       53: "drizzle", 55: "dense drizzle", 61: "light rain", 63: "moderate rain", 65: "heavy rain", 66: "freezing rain",
       67: "heavy freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow", 80: "rain showers", 81: "heavy showers",
       82: "violent showers", 95: "thunderstorm", 96: "thunderstorm with hail", 99: "severe thunderstorm with hail"}
_CACHE: dict = {}


@lru_cache(maxsize=2048)
def geocode(place: str, state: str = "") -> dict | None:
    try:
        r = httpx.get("https://geocoding-api.open-meteo.com/v1/search",
                      params={"name": place, "count": 10, "language": "en", "countryCode": "IN", "format": "json"},
                      headers=UA, timeout=8)
        res = r.json().get("results") or []
    except Exception:
        return None
    if not res:
        return None
    if state:
        st = [x for x in res if state.lower() in (x.get("admin1") or "").lower()]
        res = st or res
    # prefer populated places / admin areas with the largest population
    res.sort(key=lambda x: (x.get("feature_code", "").startswith("PPL") or x.get("feature_code", "").startswith("ADM"),
                            x.get("population") or 0), reverse=True)
    x = res[0]
    return {"name": x["name"], "state": x.get("admin1", ""), "district": x.get("admin2", ""), "lat": x["latitude"],
            "lon": x["longitude"]}


def forecast(lat: float, lon: float) -> dict | None:
    key = (round(lat, 2), round(lon, 2))
    if key in _CACHE and time.time() - _CACHE[key][0] < 1800:
        return _CACHE[key][1]
    try:
        r = httpx.get("https://api.open-meteo.com/v1/forecast", headers=UA, timeout=10, params={
            "latitude": lat, "longitude": lon, "timezone": "Asia/Kolkata", "forecast_days": 7,
            "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,weather_code",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,"
                     "wind_speed_10m_max,relative_humidity_2m_max"})
        data = r.json()
    except Exception:
        return None
    if "daily" not in data:
        return None
    _CACHE[key] = (time.time(), data)
    return data


def advisories(data: dict) -> list[dict]:
    d = data["daily"]
    adv = []
    rain2 = max((d["precipitation_probability_max"][i] or 0) for i in range(min(2, len(d["time"]))))
    rain_mm3 = sum((d["precipitation_sum"][i] or 0) for i in range(min(3, len(d["time"]))))
    wind = max((d["wind_speed_10m_max"][i] or 0) for i in range(min(2, len(d["time"]))))
    tmax = max(d["temperature_2m_max"][:3])
    tmin = min(d["temperature_2m_min"][:3])
    hum = max((x or 0) for x in d["relative_humidity_2m_max"][:3])
    if rain2 >= 60 or rain_mm3 >= 10:
        adv.append({"type": "rain", "text": f"Rain is likely ({rain2}% chance, ~{rain_mm3:.0f} mm in 3 days): postpone pesticide/fungicide sprays, "
                                            "urea top-dressing and irrigation; keep field drainage channels open.", "vals": {"p": rain2, "mm": round(rain_mm3)}})
    elif rain2 <= 20:
        spray = "suitable for spraying and field operations" if wind < 15 else "suitable for field operations"
        adv.append({"type": "dry", "text": f"No significant rain expected in the next 2 days: {spray}; irrigate as per crop stage.",
                    "vals": {"calm": wind < 15}})
    if wind >= 15:
        adv.append({"type": "wind", "text": f"Wind up to {wind:.0f} km/h: avoid spraying (drift) - spray in calm early-morning hours.", "vals": {"wind": round(wind)}})
    if tmax >= 40:
        adv.append({"type": "heat", "text": f"Heat stress (max {tmax:.0f}°C): give light irrigation in the evening and mulch; protect nursery and young plants.", "vals": {"t": round(tmax)}})
    if tmin <= 4:
        adv.append({"type": "frost", "text": f"Frost risk (min {tmin:.0f}°C): give light irrigation in the evening and protect seedlings/vegetables.", "vals": {"t": round(tmin)}})
    if hum >= 85 and 18 <= tmax <= 32:
        adv.append({"type": "disease", "text": "High humidity with moderate temperature favours fungal diseases (blight, mildew, blast): "
                                               "scout fields and keep a preventive fungicide ready.", "vals": {"h": round(hum)}})
    return adv


def weather_report(place: str, state: str = "") -> dict | None:
    g = geocode(place, state)
    if not g:
        return None
    data = forecast(g["lat"], g["lon"])
    if not data:
        return None
    d = data["daily"]
    days = [{"date": d["time"][i], "summary": WMO.get(d["weather_code"][i], "-"), "tmax": d["temperature_2m_max"][i],
             "tmin": d["temperature_2m_min"][i], "rain_mm": d["precipitation_sum"][i], "rain_prob": d["precipitation_probability_max"][i],
             "wind": d["wind_speed_10m_max"][i]} for i in range(len(d["time"]))]
    cur = data.get("current", {})
    return {"location": g, "current": {"temp": cur.get("temperature_2m"), "humidity": cur.get("relative_humidity_2m"),
                                       "wind": cur.get("wind_speed_10m"), "summary": WMO.get(cur.get("weather_code"), "-")},
            "days": days, "advisories": advisories(data), "source": "Open-Meteo (open-meteo.com) forecast API",
            "source_url": f"https://open-meteo.com/en/docs?latitude={g['lat']}&longitude={g['lon']}"}
