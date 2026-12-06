"""Assemble the retrieval knowledge base from real sources into one document collection.

Documents (all with provenance):
  * KCC answer passages            Kisan Call Centre logs (Govt. of India, data.gov.in)       prepare_kcc.py
  * Curated scheme cards           official portals / PIB / AIR, as-of dated                  scheme_cards.py
  * 865 central + state schemes    myScheme listings via Kisan Sarathi (Powered by myScheme)  scrape_kisansarathi.py
  * Crop disease library           PlantVillage (Penn State) disease & pest descriptions      scrape_plantvillage_library.py
  * MSP tables                     CCEA decisions as reported by DD News / AIR                data/kb/msp.json
Outputs: data/kb/{schemes.json, schemes_long_tail.json, disease_classes.json}, cache/kb/kb_docs.jsonl
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from rapidfuzz import fuzz, process

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.config import CACHE_DIR, KB_DIR, RAW_DIR  # noqa: E402
import scheme_cards as SC  # noqa: E402

OUT = CACHE_DIR / "kb"
OUT.mkdir(parents=True, exist_ok=True)

# class -> (crop, crop_hi, disease, disease_hi, kind, pv_slug, pv_name, search terms for KCC advice)
DISEASE_CLASSES = {
    "Apple___Apple_scab": ("Apple", "सेब", "Apple scab", "सेब का स्कैब (पपड़ी रोग)", "fungal", "apple", "Apple scab", "apple scab"),
    "Apple___Black_rot": ("Apple", "सेब", "Black rot", "सेब का काला सड़न", "fungal", "apple", "Black rot", "apple black rot"),
    "Apple___Cedar_apple_rust": ("Apple", "सेब", "Cedar apple rust", "सीडर एप्पल रस्ट (गेरुआ)", "fungal", "apple", "Cedar apple rust", "apple rust"),
    "Apple___healthy": ("Apple", "सेब", "Healthy", "स्वस्थ", "healthy", "", "", "apple"),
    "Blueberry___healthy": ("Blueberry", "ब्लूबेरी", "Healthy", "स्वस्थ", "healthy", "", "", "blueberry"),
    "Cherry_(including_sour)___Powdery_mildew": ("Cherry", "चेरी", "Powdery mildew", "चूर्णिल आसिता (पाउडरी मिल्ड्यू)", "fungal", "cherry-including-sour", "Powdery mildew", "powdery mildew"),
    "Cherry_(including_sour)___healthy": ("Cherry", "चेरी", "Healthy", "स्वस्थ", "healthy", "", "", "cherry"),
    "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot": ("Maize", "मक्का", "Gray leaf spot (Cercospora)", "मक्का का धूसर पत्ती धब्बा", "fungal", "corn-maize", "Cercospora leaf spot (Gray leaf spot)", "maize leaf spot"),
    "Corn_(maize)___Common_rust_": ("Maize", "मक्का", "Common rust", "मक्का का गेरुआ (रस्ट)", "fungal", "corn-maize", "Common rust", "maize rust"),
    "Corn_(maize)___Northern_Leaf_Blight": ("Maize", "मक्का", "Northern leaf blight (Turcicum)", "मक्का का उत्तरी पत्ती झुलसा", "fungal", "corn-maize", "Northern Leaf Blight", "maize leaf blight"),
    "Corn_(maize)___healthy": ("Maize", "मक्का", "Healthy", "स्वस्थ", "healthy", "", "", "maize"),
    "Grape___Black_rot": ("Grape", "अंगूर", "Black rot", "अंगूर का काला सड़न", "fungal", "grape", "Black rot", "grape black rot"),
    "Grape___Esca_(Black_Measles)": ("Grape", "अंगूर", "Esca (black measles)", "अंगूर का एस्का (ब्लैक मीज़ल्स)", "fungal", "grape", "Esca (Black Measles or Spanish Measles)", "grape esca"),
    "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)": ("Grape", "अंगूर", "Leaf blight (Isariopsis leaf spot)", "अंगूर का पत्ती झुलसा", "fungal", "grape", "Leaf blight (Isariopsis Leaf Spot)", "grape leaf spot"),
    "Grape___healthy": ("Grape", "अंगूर", "Healthy", "स्वस्थ", "healthy", "", "", "grape"),
    "Orange___Haunglongbing_(Citrus_greening)": ("Citrus", "संतरा / नींबू वर्गीय", "Huanglongbing (citrus greening)", "सिट्रस ग्रीनिंग (हुआंगलोंगबिंग)", "bacterial", "orange", "Huanglongbing (Citrus greening)", "citrus greening"),
    "Peach___Bacterial_spot": ("Peach", "आड़ू", "Bacterial spot", "आड़ू का जीवाणु धब्बा", "bacterial", "peach", "Bacterial spot", "peach bacterial spot"),
    "Peach___healthy": ("Peach", "आड़ू", "Healthy", "स्वस्थ", "healthy", "", "", "peach"),
    "Pepper,_bell___Bacterial_spot": ("Capsicum", "शिमला मिर्च", "Bacterial spot", "शिमला मिर्च का जीवाणु धब्बा", "bacterial", "pepper-bell", "Bacterial spot", "capsicum bacterial leaf spot"),
    "Pepper,_bell___healthy": ("Capsicum", "शिमला मिर्च", "Healthy", "स्वस्थ", "healthy", "", "", "capsicum"),
    "Potato___Early_blight": ("Potato", "आलू", "Early blight", "आलू का अगेती झुलसा", "fungal", "potato", "Potato Early Blight", "potato early blight"),
    "Potato___Late_blight": ("Potato", "आलू", "Late blight", "आलू का पछेती झुलसा", "oomycete", "potato", "Potato Late Blight", "potato late blight"),
    "Potato___healthy": ("Potato", "आलू", "Healthy", "स्वस्थ", "healthy", "", "", "potato"),
    "Raspberry___healthy": ("Raspberry", "रास्पबेरी", "Healthy", "स्वस्थ", "healthy", "", "", "raspberry"),
    "Soybean___healthy": ("Soybean", "सोयाबीन", "Healthy", "स्वस्थ", "healthy", "", "", "soybean"),
    "Squash___Powdery_mildew": ("Squash / pumpkin", "कद्दू", "Powdery mildew", "कद्दू वर्गीय फसलों का चूर्णिल आसिता", "fungal", "squash", "Powdery mildew", "pumpkin powdery mildew"),
    "Strawberry___Leaf_scorch": ("Strawberry", "स्ट्रॉबेरी", "Leaf scorch", "स्ट्रॉबेरी का पत्ती झुलसन", "fungal", "strawberry", "Leaf scorch", "strawberry leaf spot"),
    "Strawberry___healthy": ("Strawberry", "स्ट्रॉबेरी", "Healthy", "स्वस्थ", "healthy", "", "", "strawberry"),
    "Tomato___Bacterial_spot": ("Tomato", "टमाटर", "Bacterial spot", "टमाटर का जीवाणु धब्बा", "bacterial", "tomato", "Bacterial spot", "tomato bacterial leaf spot"),
    "Tomato___Early_blight": ("Tomato", "टमाटर", "Early blight", "टमाटर का अगेती झुलसा", "fungal", "tomato", "Early blight", "tomato early blight"),
    "Tomato___Late_blight": ("Tomato", "टमाटर", "Late blight", "टमाटर का पछेती झुलसा", "oomycete", "tomato", "Late blight", "tomato late blight"),
    "Tomato___Leaf_Mold": ("Tomato", "टमाटर", "Leaf mould", "टमाटर का पत्ती फफूंद", "fungal", "tomato", "Leaf Mold", "tomato leaf mould"),
    "Tomato___Septoria_leaf_spot": ("Tomato", "टमाटर", "Septoria leaf spot", "टमाटर का सेप्टोरिया पत्ती धब्बा", "fungal", "tomato", "Septoria leaf spot", "tomato leaf spot"),
    "Tomato___Spider_mites Two-spotted_spider_mite": ("Tomato", "टमाटर", "Two-spotted spider mite", "टमाटर पर लाल मकड़ी (माइट)", "pest", "tomato", "Spider mites", "tomato mites"),
    "Tomato___Target_Spot": ("Tomato", "टमाटर", "Target spot", "टमाटर का टारगेट स्पॉट", "fungal", "tomato", "Target Spot", "tomato leaf spot"),
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus": ("Tomato", "टमाटर", "Yellow leaf curl virus", "टमाटर का पीला पत्ती मोड़क विषाणु", "viral", "tomato", "Tomato Yellow Leaf Curl disease", "tomato leaf curl"),
    "Tomato___Tomato_mosaic_virus": ("Tomato", "टमाटर", "Tomato mosaic virus", "टमाटर का मोज़ेक विषाणु", "viral", "tomato", "Tomato mosaic virus", "tomato mosaic virus"),
    "Tomato___healthy": ("Tomato", "टमाटर", "Healthy", "स्वस्थ", "healthy", "", "", "tomato"),
    "Rice___Bacterial_leaf_blight": ("Rice (paddy)", "धान", "Bacterial leaf blight", "धान का जीवाणु पत्ती झुलसा", "bacterial", "rice", "Rice Bacterial blight", "paddy bacterial leaf blight"),
    "Rice___Leaf_blast": ("Rice (paddy)", "धान", "Leaf blast", "धान का झोंका (ब्लास्ट)", "fungal", "rice", "Rice blast", "paddy blast"),
    "Rice___Brown_spot": ("Rice (paddy)", "धान", "Brown spot", "धान का भूरा धब्बा", "fungal", "rice", "Brown spot", "paddy brown spot"),
    "Rice___Tungro": ("Rice (paddy)", "धान", "Tungro virus", "धान का टुंग्रो विषाणु", "viral", "rice", "Tungro", "paddy tungro"),
}
KIND_LABEL = {"fungal": "Fungal disease", "bacterial": "Bacterial disease", "viral": "Viral disease",
              "oomycete": "Water-mould (oomycete) disease", "pest": "Mite / pest damage", "healthy": "No disease detected"}


def main():
    docs = []
    # ---------------- PlantVillage library
    lib = json.loads((KB_DIR / "plantvillage_library.json").read_text(encoding="utf-8"))
    for k, e in enumerate(lib):
        crop = e["crop_slug"].replace("-", " ").replace("corn maize", "maize").replace("pepper bell", "capsicum (bell pepper)")
        text = f"{e['name']} of {crop} ({e['pathogen']}). Symptoms: {e['symptoms']} Cause: {e['cause']}. {e['comments']} Management: {e['management']}"
        docs.append({"id": f"pv:{k}", "source": "PlantVillage", "title": f"{e['name']} - {crop.title()}", "text": text,
                     "body": text, "url": e["source_url"], "crop": crop, "intent": "pest_disease", "year": 2024,
                     "meta": {"category": e["category"], "pathogen": e["pathogen"], "image": e["image"],
                              "image_credit": e["image_credit"], "image_license": e["image_license"]}})

    # ---------------- disease classes for the vision model -> library entries
    classes = {}
    for cls, (crop, crop_hi, dis, dis_hi, kind, slug, pvname, terms) in DISEASE_CLASSES.items():
        entry = None
        if slug:
            cands = [(i, x["name"]) for i, x in enumerate(lib) if x["crop_slug"] == slug]
            m = process.extractOne(pvname, [n for _, n in cands], scorer=fuzz.WRatio, score_cutoff=80)
            if m:
                entry = cands[m[2]][0]
        classes[cls] = {"class": cls, "crop": crop, "crop_hi": crop_hi, "disease": dis, "disease_hi": dis_hi, "kind": kind,
                        "kind_label": KIND_LABEL[kind], "healthy": kind == "healthy", "pv_index": entry,
                        "pv_doc": f"pv:{entry}" if entry is not None else "", "search": terms}
    missing = [c for c, v in classes.items() if not v["healthy"] and v["pv_index"] is None]
    print("disease classes:", len(classes), "unmatched library entries:", missing)
    (KB_DIR / "disease_classes.json").write_text(json.dumps(classes, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---------------- curated scheme cards
    (KB_DIR / "schemes.json").write_text(json.dumps({"as_of": SC.AS_OF, "schemes": SC.SCHEMES, "kcc": SC.KCC_INFO,
                                                     "helplines": SC.HELPLINES}, ensure_ascii=False, indent=1), encoding="utf-8")
    for s in SC.SCHEMES:
        text = (f"{s['name']} ({s['level']}). Also called: {', '.join(s['aliases'][:8])}. Benefit: {s['benefit']} "
                f"Eligibility: {s['eligibility']} How to apply: {s['how_to_apply']} Latest: {s['latest']} Helpline: {s['helpline']}")
        docs.append({"id": s["id"], "source": "Scheme card", "title": s["name"], "text": text, "body": text, "url": s["portal"],
                     "crop": "", "intent": "govt_scheme", "year": 2026, "state": s["level"] if s["level"] != "Central" else "",
                     "meta": {"level": s["level"], "sources": s["sources"], "as_of": SC.AS_OF}})
    docs.append({"id": SC.KCC_INFO["id"], "source": "Scheme card", "title": SC.KCC_INFO["name"], "text": SC.KCC_INFO["text"],
                 "body": SC.KCC_INFO["text"], "url": SC.KCC_INFO["portal"], "crop": "", "intent": "govt_scheme", "year": 2026, "meta": {}})

    # ---------------- long-tail schemes (myScheme via Kisan Sarathi)
    ks = json.loads((RAW_DIR / "schemes" / "kisansarathi_schemes.json").read_text(encoding="utf-8"))
    (KB_DIR / "schemes_long_tail.json").write_text(json.dumps(ks, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, s in enumerate(ks):
        lvl = s["level"]
        state = "" if lvl.lower().startswith("ministry") else lvl
        text = f"{s['name']} ({lvl}). {s['description']} Tags: {', '.join(s['tags'])}."
        docs.append({"id": f"ms:{k}", "source": "myScheme", "title": s["name"], "text": text, "body": text, "url": s["url"],
                     "crop": "", "intent": "govt_scheme", "year": 2026, "state": state, "meta": {"level": lvl, "tags": s["tags"]}})

    # ---------------- MSP
    msp = json.loads((KB_DIR / "msp.json").read_text(encoding="utf-8"))
    for season in msp["seasons"][:2]:
        rows = "; ".join(f"{c['crop']} Rs {c['msp']:,}/quintal" + (f" (up Rs {c['increase']})" if c.get("increase") else "")
                         for c in season["crops"])
        text = f"Minimum Support Price (MSP) {season['season']}, approved by the {season['body']} on {season['decision_date']}: {rows}. {season['remarks']}"
        docs.append({"id": f"msp:{season['season'].lower().replace(' ', '_')}", "source": "MSP", "title": f"MSP {season['season']}",
                     "text": text, "body": text, "url": season["sources"][0], "crop": "", "intent": "market_price", "year": 2026,
                     "meta": {"sources": season["sources"]}})

    # ---------------- KCC passages
    n_kcc = 0
    with open(CACHE_DIR / "kcc" / "kb_kcc.jsonl", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            docs.append({"id": r["id"], "source": "KCC", "title": r["query"], "text": f"{r['query']} {r['answer']}",
                         "body": r["answer"], "url": "https://www.data.gov.in/catalog/kisan-call-centre-kcc-transcripts-farmers-queries-answers",
                         "crop": r["crop"], "intent": r["intent"], "year": r["year"], "state": r["state"],
                         "meta": {"district": r["district"], "support": r["support"], "query_type": r["query_type"],
                                  "query": r["query"], "script": r["script"]}})
            n_kcc += 1
    with open(OUT / "kb_docs.jsonl", "w", encoding="utf-8") as f:
        for d in docs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    stats = dict(Counter(d["source"] for d in docs))
    stats["total"] = len(docs)
    (KB_DIR / "kb_stats.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")
    print(stats)


if __name__ == "__main__":
    main()
