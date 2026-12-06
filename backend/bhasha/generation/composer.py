"""Response templates in English, Hinglish (hi-Latn) and Hindi (Devanagari) + the extractive answer composer.

The extractive composer is the guaranteed-faithful fallback: it quotes the compressed source sentences verbatim
(with citations) inside a localised frame. It is used when the LLM is unavailable, too slow, or when its output
fails verification. Service answers (weather, MSP, mandi, news, schemes) are composed from structured data.
"""
from __future__ import annotations

import regex as re

L3 = ("en", "hi-Latn", "hi")


def lang3(lang: str) -> str:
    return lang if lang in L3 else "en"


T = {
    "welcome": {
        "en": "Namaste! I'm **Bhasha-Krishi**, a farm advisor that understands Hindi, English and Hinglish. Ask me about crop "
              "diseases and pests, fertilizer, seeds, government schemes, MSP and mandi prices, weather for your district, "
              "or upload a leaf photo in the Crop Doctor.",
        "hi-Latn": "Namaste! Main **Bhasha-Krishi** hoon - aapka kheti salahkar. Hindi, English ya Hinglish mein poochiye: fasal "
                   "ke rog aur keet, khad, beej, sarkari yojana, MSP / mandi bhav, aapke zile ka mausam - ya Crop Doctor mein "
                   "patti ki photo daaliye.",
        "hi": "नमस्ते! मैं **भाषा-कृषि** हूँ - आपका खेती सलाहकार। हिंदी, अंग्रेज़ी या हिंग्लिश में पूछिए: फसल के रोग और कीट, खाद, "
              "बीज, सरकारी योजनाएँ, MSP / मंडी भाव, आपके ज़िले का मौसम - या Crop Doctor में पत्ती की फोटो डालिए।",
    },
    "thanks": {
        "en": "You're welcome! Wishing you a good harvest. For anything urgent you can also call the Kisan Call Centre at 1800-180-1551 (free).",
        "hi-Latn": "Aapka swagat hai! Achhi fasal ki shubhkamnayein. Zaroori sawal ke liye Kisan Call Centre 1800-180-1551 (muft) par bhi call kar sakte hain.",
        "hi": "आपका स्वागत है! अच्छी फसल की शुभकामनाएँ। ज़रूरी सवाल के लिए किसान कॉल सेंटर 1800-180-1551 (निःशुल्क) पर भी कॉल कर सकते हैं।",
    },
    "oos": {
        "en": "I'm a farming assistant, so I can't help with that. I can answer questions on crops, pests and diseases, fertilizer, "
              "seeds, government schemes, MSP / mandi prices and weather.",
        "hi-Latn": "Main kheti salahkar hoon, isliye is sawal mein madad nahi kar paunga. Fasal, keet-rog, khad, beej, sarkari yojana, "
                   "MSP / mandi bhav aur mausam ke baare mein poochiye.",
        "hi": "मैं खेती सलाहकार हूँ, इसलिए इस सवाल में मदद नहीं कर पाऊँगा। फसल, कीट-रोग, खाद, बीज, सरकारी योजना, MSP / मंडी भाव "
              "और मौसम के बारे में पूछिए।",
    },
    "clarify_location": {
        "en": "Which village, town or district are you in? I'll fetch the forecast for that place.",
        "hi-Latn": "Aap kis gaon, shahar ya zile mein hain? Main wahan ka mausam bata deta hoon.",
        "hi": "आप किस गाँव, शहर या ज़िले में हैं? मैं वहाँ का मौसम बता देता हूँ।",
    },
    "clarify_crop": {
        "en": "Which crop do you want the price for (for example wheat, paddy, cotton, mustard)?",
        "hi-Latn": "Kis fasal ka bhav chahiye (jaise gehun, dhan, kapas, sarson)?",
        "hi": "किस फसल का भाव चाहिए (जैसे गेहूं, धान, कपास, सरसों)?",
    },
    "clarify_crop_problem": {
        "en": "Which crop has this problem (for example wheat, paddy, cotton, tomato)?",
        "hi-Latn": "Yeh samasya kis fasal mein hai (jaise gehun, dhan, kapas, tamatar)?",
        "hi": "यह समस्या किस फसल में है (जैसे गेहूं, धान, कपास, टमाटर)?",
    },
    "place_not_found": {
        "en": "I couldn't find \"{place}\" on the map. Please type your district name (for example: Karnal, Nashik, Guntur).",
        "hi-Latn": "\"{place}\" naksha mein nahi mila. Kripya apne zile ka naam likhiye (jaise Karnal, Nashik, Guntur).",
        "hi": "\"{place}\" नक्शे में नहीं मिला। कृपया अपने ज़िले का नाम लिखिए (जैसे करनाल, नासिक, गुंटूर)।",
    },
    "no_answer": {
        "en": "I couldn't find a reliable answer to this in the Kisan Call Centre records or official sources. Please call the Kisan "
              "Call Centre at 1800-180-1551 (free, 6 am - 10 pm) or contact your nearest Krishi Vigyan Kendra.",
        "hi-Latn": "Iska bharosemand jawab KCC records ya sarkari sources mein nahi mila. Kripya Kisan Call Centre 1800-180-1551 "
                   "(muft, subah 6 se raat 10) par call karein ya nazdeeki Krishi Vigyan Kendra se sampark karein.",
        "hi": "इसका भरोसेमंद जवाब KCC रिकॉर्ड या सरकारी स्रोतों में नहीं मिला। कृपया किसान कॉल सेंटर 1800-180-1551 (निःशुल्क, सुबह 6 "
              "से रात 10) पर कॉल करें या नज़दीकी कृषि विज्ञान केंद्र से संपर्क करें।",
    },
    "advice_header": {
        "en": "What Kisan Call Centre experts and official sources advise{about}:",
        "hi-Latn": "KCC visheshagyon aur sarkari sources ki salah{about}:",
        "hi": "किसान कॉल सेंटर विशेषज्ञों और सरकारी स्रोतों की सलाह{about}:",
    },
    "ppe": {
        "en": "Safety: read the label before use, wear gloves and a mask while spraying, and keep chemicals away from children, food and animals.",
        "hi-Latn": "Suraksha: istemal se pehle label padhein, spray karte waqt dastane aur mask pehnein, aur dawa bachchon, khane aur pashuon se door rakhein.",
        "hi": "सुरक्षा: प्रयोग से पहले लेबल पढ़ें, छिड़काव के समय दस्ताने और मास्क पहनें, और दवा को बच्चों, भोजन और पशुओं से दूर रखें।",
    },
    "verify_note": {
        "en": "Doses differ by product formulation - confirm with your local agriculture officer or KVK before spraying.",
        "hi-Latn": "Dawa ki matra product ke hisaab se badalti hai - spray se pehle sthaniya krishi adhikari ya KVK se pushti kar lein.",
        "hi": "दवा की मात्रा उत्पाद के हिसाब से बदलती है - छिड़काव से पहले स्थानीय कृषि अधिकारी या KVK से पुष्टि कर लें।",
    },
}

ABOUT = {
    "en": lambda c, p: (f" on {p} in {c}" if c and p else f" on {p}" if p else f" for {c}" if c else ""),
    "hi-Latn": lambda c, p: (f" ({c} mein {p})" if c and p else f" ({p})" if p else f" ({c})" if c else ""),
    "hi": lambda c, p: (f" ({c} में {p})" if c and p else f" ({p})" if p else f" ({c})" if c else ""),
}


def t(key: str, lang: str, **kw) -> str:
    s = T[key][lang3(lang)]
    return s.format(**kw) if kw else s


def entity_names(entities: list[dict], lang: str) -> dict:
    """Crop / problem names for templates: the farmer's own words for Hindi/Hinglish, canonical names for English."""
    out = {}
    for e in entities:
        typ = {"CROP": "crop", "DISEASE": "problem", "PEST": "problem", "SYMPTOM": "problem", "SCHEME": "scheme"}.get(e["type"])
        if typ and typ not in out:
            out[typ] = e["canonical"] if lang3(lang) == "en" else e["text"]
    return out


# ------------------------------------------------------------------------------------------------ follow-ups
def followups(intent: str, names: dict, lang: str, slots: dict | None = None) -> list[str]:
    L = lang3(lang)
    c = names.get("crop", "")
    p = names.get("problem", "")
    s = names.get("scheme", "")
    F = {
        "pest_disease": {
            "en": [f"Organic control for {p or 'this problem'}?", f"Resistant varieties of {c or 'this crop'}?",
                   "Is the weather OK for spraying this week?", f"Fertilizer schedule for {c or 'this crop'}?"],
            "hi-Latn": [f"{p or 'is rog'} ka jaivik upay?", f"{c or 'is fasal'} ki rog-rodhi kism kaunsi hai?",
                        "Is hafte spray ke liye mausam theek hai?", f"{c or 'is fasal'} mein khad kitni dein?"],
            "hi": [f"{p or 'इस रोग'} का जैविक उपचार?", f"{c or 'इस फसल'} की रोग-रोधी किस्म कौन-सी है?",
                   "इस हफ़्ते छिड़काव के लिए मौसम ठीक है?", f"{c or 'इस फसल'} में खाद कितनी दें?"]},
        "nutrient_fertilizer": {
            "en": ["How do I get my soil tested?", "Signs of zinc deficiency?", f"Organic manure for {c or 'my crop'}?"],
            "hi-Latn": ["Mitti ki jaanch kaise karayein?", "Zinc ki kami ke lakshan?", f"{c or 'fasal'} ke liye jaivik khad?"],
            "hi": ["मिट्टी की जाँच कैसे कराएँ?", "जिंक की कमी के लक्षण?", f"{c or 'फसल'} के लिए जैविक खाद?"]},
        "varieties_seeds": {
            "en": [f"Sowing time for {c or 'this crop'}?", "Seed rate per acre?", "How to treat seed before sowing?"],
            "hi-Latn": [f"{c or 'is fasal'} ki buvai ka samay?", "Prati acre beej dar?", "Buvai se pehle beej upchar kaise karein?"],
            "hi": [f"{c or 'इस फसल'} की बुवाई का समय?", "प्रति एकड़ बीज दर?", "बुवाई से पहले बीज उपचार कैसे करें?"]},
        "weed_management": {
            "en": [f"Herbicide for weeds in {c or 'my crop'}?", "Non-chemical weed control?"],
            "hi-Latn": [f"{c or 'fasal'} mein kharpatvar nashak kaunsa?", "Bina dawa kharpatvar kaise rokein?"],
            "hi": [f"{c or 'फसल'} में खरपतवार नाशक कौन-सा?", "बिना दवा खरपतवार कैसे रोकें?"]},
        "govt_scheme": {
            "en": [f"Who is eligible for {s or 'this scheme'}?", f"How to apply for {s or 'this scheme'}?", "PM-KISAN latest instalment?",
                   "Crop insurance (PMFBY) details?"],
            "hi-Latn": [f"{s or 'is yojana'} ke liye kaun patra hai?", f"{s or 'is yojana'} mein aavedan kaise karein?",
                        "PM Kisan ki latest kist?", "Fasal bima (PMFBY) ki jaankari?"],
            "hi": [f"{s or 'इस योजना'} के लिए कौन पात्र है?", f"{s or 'इस योजना'} में आवेदन कैसे करें?", "पीएम किसान की नवीनतम किस्त?",
                   "फसल बीमा (PMFBY) की जानकारी?"]},
        "market_price": {
            "en": ["MSP of wheat for 2027-28?", "MSP of paddy this kharif?", f"Mandi price of {c or 'onion'} today?"],
            "hi-Latn": ["Gehun ka MSP 2027-28?", "Dhan ka MSP is kharif?", f"Aaj {c or 'pyaaz'} ka mandi bhav?"],
            "hi": ["गेहूं का MSP 2027-28?", "धान का MSP इस खरीफ़?", f"आज {c or 'प्याज़'} का मंडी भाव?"]},
        "weather": {
            "en": ["Should I irrigate this week?", "Is it safe to spray pesticide now?", "Weather in Nashik"],
            "hi-Latn": ["Kya is hafte sinchai karun?", "Abhi dawa ka spray karna theek hai?", "Nashik ka mausam"],
            "hi": ["क्या इस हफ़्ते सिंचाई करूँ?", "अभी दवा का छिड़काव करना ठीक है?", "नासिक का मौसम"]},
        "news": {
            "en": ["PM-KISAN latest instalment?", "Latest MSP announcement?"],
            "hi-Latn": ["PM Kisan ki latest kist?", "MSP ki taaza ghoshna?"],
            "hi": ["पीएम किसान की नवीनतम किस्त?", "MSP की ताज़ा घोषणा?"]},
        "greeting": {
            "en": ["My wheat leaves have yellow stripes", "When is the next PM-KISAN instalment?", "Weather in Ludhiana", "MSP of mustard?"],
            "hi-Latn": ["mere gehu me peela rog lag gaya hai", "PM Kisan ki agli kist kab aayegi?", "Ludhiana ka mausam", "sarson ka MSP kitna hai?"],
            "hi": ["मेरे गेहूं में पीला रोग लग गया है", "पीएम किसान की अगली किस्त कब आएगी?", "लुधियाना का मौसम", "सरसों का MSP कितना है?"]},
    }
    F["out_of_scope"] = F["greeting"]
    F["soil_testing"] = F["nutrient_fertilizer"]
    F["cultural_practice"] = F["varieties_seeds"]
    for k in ("mechanization", "animal_husbandry"):
        F[k] = {"en": ["Government subsidy for farm machinery?", "Kisan Credit Card details?"],
                "hi-Latn": ["Krishi yantra par sarkari subsidy?", "Kisan Credit Card ki jaankari?"],
                "hi": ["कृषि यंत्र पर सरकारी सब्सिडी?", "किसान क्रेडिट कार्ड की जानकारी?"]}
    return F.get(intent, F["greeting"])[L][:4]


# ------------------------------------------------------------------------------------------------ RAG fallback
_SENT = re.compile(r"(?<=[.!?।])\s+")


def extractive(contexts: list[dict], lang: str, names: dict, k: int = 3) -> str:
    """Faithful-by-construction answer: verbatim source sentences with citations inside a localised frame."""
    if not contexts:
        return t("no_answer", lang)
    L = lang3(lang)
    about = ABOUT[L](names.get("crop", ""), names.get("problem", ""))
    lines = [t("advice_header", lang, about=about)]
    seen = set()
    for c in contexts[: k + 2]:
        sents = [s.strip() for s in _SENT.split(c["text"]) if len(s.strip()) > 12]
        body = " ".join(sents[:2]) if sents else c["text"]
        body = body[:260].rsplit(" ", 1)[0] + "…" if len(body) > 260 else body
        key = re.sub(r"\W+", "", body.lower())[:60]
        if key in seen:
            continue
        seen.add(key)
        lines.append(f"- {body} [{c['ref']}]")
        if len(lines) > k:
            break
    return "\n".join(lines)


# ------------------------------------------------------------------------------------------------ services
WMO_HI = {"clear sky": ("saaf aasmaan", "साफ़ आसमान"), "mainly clear": ("zyadatar saaf", "ज़्यादातर साफ़"),
          "partly cloudy": ("aanshik badal", "आंशिक बादल"), "overcast": ("ghane badal", "घने बादल"), "fog": ("kohra", "कोहरा"),
          "rime fog": ("ghana kohra", "घना कोहरा"), "light drizzle": ("halki boonda-baandi", "हल्की बूंदाबांदी"),
          "drizzle": ("boonda-baandi", "बूंदाबांदी"), "dense drizzle": ("tez boonda-baandi", "तेज़ बूंदाबांदी"),
          "light rain": ("halki baarish", "हल्की बारिश"), "moderate rain": ("madhyam baarish", "मध्यम बारिश"),
          "heavy rain": ("tez baarish", "तेज़ बारिश"), "rain showers": ("bauchhaar", "बौछारें"),
          "heavy showers": ("tez bauchhaar", "तेज़ बौछारें"), "violent showers": ("bahut tez baarish", "बहुत तेज़ बारिश"),
          "thunderstorm": ("aandhi-toofan", "आंधी-तूफ़ान"), "thunderstorm with hail": ("toofan aur ole", "तूफ़ान और ओले"),
          "severe thunderstorm with hail": ("tez toofan aur ole", "तेज़ तूफ़ान और ओले")}


def _wmo(s: str, L: str) -> str:
    if L == "en" or s not in WMO_HI:
        return s
    return WMO_HI[s][0 if L == "hi-Latn" else 1]


ADV = {
    "rain": {"en": "Rain likely ({p}% chance, ~{mm} mm in 3 days): postpone spraying, urea top-dressing and irrigation; keep drainage channels open.",
             "hi-Latn": "Baarish ki sambhavna ({p}%, 3 din mein ~{mm} mm): spray, urea ki top-dressing aur sinchai abhi rokein; khet se paani nikaasi khuli rakhein.",
             "hi": "बारिश की संभावना ({p}%, 3 दिन में ~{mm} mm): छिड़काव, यूरिया टॉप-ड्रेसिंग और सिंचाई अभी रोकें; खेत की जल-निकासी खुली रखें।"},
    "dry": {"en": "No significant rain in the next 2 days: {ops}; irrigate according to crop stage.",
            "hi-Latn": "Agle 2 din khaas baarish nahi: {ops}; fasal ki avastha ke hisaab se sinchai karein.",
            "hi": "अगले 2 दिन ख़ास बारिश नहीं: {ops}; फसल की अवस्था के हिसाब से सिंचाई करें।"},
    "wind": {"en": "Wind up to {wind} km/h: avoid spraying (drift) - spray in calm early-morning hours.",
             "hi-Latn": "Hawa {wind} km/h tak: spray na karein (dawa udd jaati hai) - shaant subah ke samay spray karein.",
             "hi": "हवा {wind} km/h तक: छिड़काव न करें (दवा उड़ जाती है) - शांत सुबह के समय छिड़काव करें।"},
    "heat": {"en": "Heat stress (max {t}°C): give light irrigation in the evening and mulch; protect nursery and young plants.",
             "hi-Latn": "Garmi ka asar (adhiktam {t}°C): shaam ko halki sinchai aur mulching karein; nursery aur chhote paudhon ko bachayein.",
             "hi": "गर्मी का असर (अधिकतम {t}°C): शाम को हल्की सिंचाई और मल्चिंग करें; नर्सरी और छोटे पौधों को बचाएँ।"},
    "frost": {"en": "Frost risk (min {t}°C): light irrigation in the evening; cover seedlings and vegetables.",
              "hi-Latn": "Pale ka khatra (nyuntam {t}°C): shaam ko halki sinchai karein; paudh aur sabziyon ko dhakein.",
              "hi": "पाले का ख़तरा (न्यूनतम {t}°C): शाम को हल्की सिंचाई करें; पौध और सब्ज़ियों को ढकें।"},
    "disease": {"en": "High humidity ({h}%) with mild temperature favours fungal diseases (blight, mildew, blast): scout fields and keep a preventive fungicide ready.",
                "hi-Latn": "Zyada nami ({h}%) aur halka taapmaan phaphoond rogon (jhulsa, mildew, blast) ke liye anukool hai: khet ki nigrani karein.",
                "hi": "ज़्यादा नमी ({h}%) और हल्का तापमान फफूंद रोगों (झुलसा, मिल्ड्यू, ब्लास्ट) के अनुकूल है: खेत की निगरानी करें।"},
}
DRY_OPS = {"en": ("suitable for spraying and field operations", "suitable for field operations"),
           "hi-Latn": ("spray aur khet ke kaam ke liye theek", "khet ke kaam ke liye theek"),
           "hi": ("छिड़काव और खेत के काम के लिए ठीक", "खेत के काम के लिए ठीक")}


def weather_text(rep: dict, lang: str) -> str:
    L = lang3(lang)
    loc = rep["location"]
    place = ", ".join(x for x in (loc["name"], loc.get("district") if loc.get("district") != loc["name"] else "", loc.get("state")) if x)
    cur, d0 = rep["current"], rep["days"][0]
    rain_days = [d for d in rep["days"][:7] if (d["rain_prob"] or 0) >= 50 or (d["rain_mm"] or 0) >= 2]
    head = {
        "en": f"**{place}** - now {cur['temp']}°C, {_wmo(cur['summary'], L)}, humidity {cur['humidity']}%. "
              f"Today {d0['tmin']:.0f}-{d0['tmax']:.0f}°C. " + (f"Rain expected on {len(rain_days)} of the next 7 days." if rain_days
                                                               else "No rain expected in the next 7 days."),
        "hi-Latn": f"**{place}** - abhi {cur['temp']}°C, {_wmo(cur['summary'], L)}, nami {cur['humidity']}%. "
                   f"Aaj {d0['tmin']:.0f}-{d0['tmax']:.0f}°C. " + (f"Agle 7 din mein {len(rain_days)} din baarish ki sambhavna." if rain_days
                                                                    else "Agle 7 din baarish ki sambhavna nahi."),
        "hi": f"**{place}** - अभी {cur['temp']}°C, {_wmo(cur['summary'], L)}, नमी {cur['humidity']}%. "
              f"आज {d0['tmin']:.0f}-{d0['tmax']:.0f}°C. " + (f"अगले 7 दिनों में {len(rain_days)} दिन बारिश की संभावना।" if rain_days
                                                            else "अगले 7 दिन बारिश की संभावना नहीं।"),
    }[L]
    lines = [head]
    for a in rep["advisories"]:
        v = a.get("vals", {})
        if a["type"] == "dry":
            lines.append("- " + ADV["dry"][L].format(ops=DRY_OPS[L][0 if v.get("calm", True) else 1]))
        elif a["type"] in ADV:
            try:
                lines.append("- " + ADV[a["type"]][L].format(**v))
            except KeyError:
                lines.append("- " + a["text"])
    src = {"en": "Source: Open-Meteo 7-day forecast; advisories follow IMD/ICAR agromet bulletin practice.",
           "hi-Latn": "Srot: Open-Meteo 7-din forecast; salah IMD/ICAR agromet bulletin ke tareeke par.",
           "hi": "स्रोत: Open-Meteo 7-दिन पूर्वानुमान; सलाह IMD/ICAR एग्रोमेट बुलेटिन के अनुसार।"}[L]
    return "\n".join(lines) + "\n\n" + src


def msp_text(rows: list[dict], crop_name: str, lang: str) -> str:
    L = lang3(lang)
    out = []
    for r in rows:
        nm = r.get("crop") or crop_name
        inc = r.get("increase")
        prev = r.get("prev")
        if L == "en":
            s = f"- **{nm}** ({r['season']}): **₹{r['msp']:,}/quintal**"
            if prev:
                s += f" - up ₹{inc:,} from ₹{prev:,} in {r.get('prev_season') or 'the previous season'}"
        elif L == "hi-Latn":
            s = f"- **{nm}** ({r['season']}): **₹{r['msp']:,} prati quintal**"
            if prev:
                s += f" - pichhle seazn (₹{prev:,}) se ₹{inc:,} zyada"
        else:
            s = f"- **{nm}** ({r['season']}): **₹{r['msp']:,} प्रति क्विंटल**"
            if prev:
                s += f" - पिछले सीज़न (₹{prev:,}) से ₹{inc:,} अधिक"
        if r.get("cost") and r.get("margin_pct"):
            s += {"en": f"; cost of production ₹{r['cost']:,}, margin {r['margin_pct']}%", "hi-Latn": f"; laagat ₹{r['cost']:,}, munafa {r['margin_pct']}%",
                  "hi": f"; लागत ₹{r['cost']:,}, लाभ {r['margin_pct']}%"}[L]
        out.append(s)
    head = {"en": "Minimum Support Price (MSP) announced by the Government of India:",
            "hi-Latn": "Bharat sarkar dwara ghoshit Nyuntam Samarthan Mulya (MSP):",
            "hi": "भारत सरकार द्वारा घोषित न्यूनतम समर्थन मूल्य (MSP):"}[L]
    dec = rows[0].get("decision_date", "") if rows else ""
    src = {"en": f"Source: Cabinet (CCEA) decision {dec}, reported by DD News / AIR.",
           "hi-Latn": f"Srot: Cabinet (CCEA) nirnay {dec}, DD News / AIR.",
           "hi": f"स्रोत: कैबिनेट (CCEA) निर्णय {dec}, DD News / AIR."}[L]
    return head + "\n" + "\n".join(out) + "\n\n" + src


def mandi_text(res: dict, crop_name: str, lang: str) -> str:
    L = lang3(lang)
    if not res.get("ok"):
        return {"en": f"Live mandi prices for {crop_name} are not available right now ({res.get('reason', 'no data')}). You can check agmarknet.gov.in or the e-NAM app.",
                "hi-Latn": f"{crop_name} ke live mandi bhav abhi uplabdh nahi ({res.get('reason', 'data nahi')}). agmarknet.gov.in ya e-NAM app par dekh sakte hain.",
                "hi": f"{crop_name} के लाइव मंडी भाव अभी उपलब्ध नहीं ({res.get('reason', 'डेटा नहीं')})। agmarknet.gov.in या e-NAM ऐप पर देख सकते हैं।"}[L]
    rows = [r for r in res["rows"] if r.get("modal")][:5]
    head = {"en": f"Today's mandi prices for **{crop_name}** (₹/quintal, Agmarknet):", "hi-Latn": f"**{crop_name}** ke aaj ke mandi bhav (₹/quintal, Agmarknet):",
            "hi": f"**{crop_name}** के आज के मंडी भाव (₹/क्विंटल, Agmarknet):"}[L]
    lines = [f"- {r['market']} ({r['district']}, {r['state']}): modal ₹{r['modal']:,.0f} (min ₹{r['min']:,.0f} - max ₹{r['max']:,.0f}), {r['date']}" for r in rows]
    return head + "\n" + "\n".join(lines)


def news_text(res: dict, lang: str) -> str:
    L = lang3(lang)
    if not res.get("ok"):
        return {"en": "I couldn't fetch the latest farm news right now. Please try again in a minute.",
                "hi-Latn": "Abhi taaza kheti samachar nahi mil paaye. Thodi der baad dobara koshish karein.",
                "hi": "अभी ताज़ा खेती समाचार नहीं मिल पाए। थोड़ी देर बाद दोबारा कोशिश करें।"}[L]
    head = {"en": "Latest farm news (Google News, India edition):", "hi-Latn": "Kheti ki taaza khabrein (Google News India):",
            "hi": "खेती की ताज़ा ख़बरें (Google News India):"}[L]
    return head + "\n" + "\n".join(f"- {i['title']} - *{i['source']}*" for i in res["items"][:6])


def scheme_text(s: dict, lang: str, focus: str = "") -> str:
    """Structured scheme card (verbatim official facts; field labels localised)."""
    L = lang3(lang)
    lab = {"benefit": ("Benefit", "Laabh", "लाभ"), "eligibility": ("Who can apply", "Kaun patra hai", "पात्रता"),
           "how_to_apply": ("How to apply", "Aavedan kaise karein", "आवेदन कैसे करें"), "latest": ("Latest", "Taaza update", "ताज़ा अपडेट"),
           "helpline": ("Helpline", "Helpline", "हेल्पलाइन")}
    i = L3.index(L)
    order = ["latest", "benefit", "eligibility", "how_to_apply", "helpline"]
    if focus in order:
        order.remove(focus)
        order.insert(0, focus)
    lines = [f"**{s['name']}**"]
    for k in order:
        if s.get(k):
            lines.append(f"- **{lab[k][i]}:** {s[k]}")
    if s.get("portal"):
        lines.append(f"- Portal: {s['portal']}")
    return "\n".join(lines)
