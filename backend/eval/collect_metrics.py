"""Gather every dataset statistic and evaluation result into data/eval/results/summary.json.

That one file feeds the website (/api/stats) and the report tables, and it keeps the numbers inside the
repository even when the heavy model folder is absent.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.config import EVAL_DIR, KB_DIR, MODELS_DIR, ONTOLOGY_DIR  # noqa: E402

OUT = EVAL_DIR / "results"


def load(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def r4(x):
    return round(float(x), 4) if x is not None else None


def main():
    kcc = load(KB_DIR / "kcc_stats.json") or {}
    kb = load(KB_DIR / "kb_stats.json") or {}
    onto = (load(ONTOLOGY_DIR / "ontology.json") or {}).get("meta", {})
    lid = load(MODELS_DIR / "lid" / "metrics.json") or {}
    lidm = load(MODELS_DIR / "lid_muril" / "metrics.json") or {}
    tl = load(MODELS_DIR / "translit_hi" / "metrics.json") or {}
    ib = load(MODELS_DIR / "intent_baselines" / "metrics.json") or {}
    nlu = load(MODELS_DIR / "nlu_muril" / "metrics.json") or {}
    ner = load(MODELS_DIR / "ner_crf" / "metrics.json") or {}
    dis = load(MODELS_DIR / "disease" / "metrics.json") or {}
    ret = load(OUT / "retrieval.json") or {}
    gen = load(OUT / "generation.json") or {}
    gold = load(OUT / "ner_gold.json") or {}
    ens = load(OUT / "intent_ensemble.json") or {}
    schemes = load(KB_DIR / "schemes.json") or {}

    def m(d, *keys):
        for k in keys:
            d = (d or {}).get(k)
        return d

    intent_rows = [
        {"model": "TF-IDF + Complement NB", "family": "classical ML", **{k: r4(m(ib, "complement_nb", k)) for k in ("accuracy", "macro_f1", "weighted_f1")}},
        {"model": "TF-IDF + Logistic Regression", "family": "classical ML", **{k: r4(m(ib, "logistic_regression", k)) for k in ("accuracy", "macro_f1", "weighted_f1")}},
        {"model": "TF-IDF + Linear SVM", "family": "classical ML", **{k: r4(m(ib, "linear_svm", k)) for k in ("accuracy", "macro_f1", "weighted_f1")}},
        {"model": "LR + confident learning (cleaned labels)", "family": "classical ML + data cleaning",
         **{k: r4(m(ib, "logistic_regression_cleaned", k)) for k in ("accuracy", "macro_f1", "weighted_f1")}},
    ]
    ens_t = ens.get("test", {})
    if ens_t.get("MuRIL joint"):
        intent_rows.append({"model": "MuRIL joint intent+NER (fine-tuned)", "family": "transformer (DL)",
                            **{k: r4(ens_t["MuRIL joint"].get(k)) for k in ("accuracy", "macro_f1", "weighted_f1")}})
    elif nlu.get("intent"):
        intent_rows.append({"model": "MuRIL joint intent+NER (fine-tuned)", "family": "transformer (DL)",
                            **{k: r4(nlu["intent"].get(k)) for k in ("accuracy", "macro_f1", "weighted_f1")}})
    if ens_t.get("Ensemble (dev-tuned)"):
        intent_rows.append({"model": f"MuRIL + TF-IDF ensemble (w={ens.get('best_w_muril_on_dev')}, tuned on dev) - deployed",
                            "family": "ensemble", **{k: r4(ens_t["Ensemble (dev-tuned)"].get(k)) for k in ("accuracy", "macro_f1", "weighted_f1")}})
    ner_rows = [
        {"model": "CRF (lexical + gazetteer features)", "silver_f1": r4(m(ner, "silver_test", "f1")),
         "silver_macro_f1": r4(m(ner, "silver_test", "macro_f1")), "fuzzy_subset_f1": r4(m(ner, "silver_test_fuzzy_subset", "f1"))},
    ]
    nn = nlu.get("ner") or nlu.get("ner_silver_test")
    if nn:
        ner_rows.append({"model": "MuRIL joint (token classification)", "silver_f1": r4(nn.get("f1")),
                         "silver_macro_f1": r4(nn.get("macro_f1")), "fuzzy_subset_f1": r4(m(nlu, "ner_fuzzy", "f1")),
                         "precision": r4(nn.get("precision")), "recall": r4(nn.get("recall"))})
    summary = {
        "generated": time.strftime("%Y-%m-%d %H:%M"),
        "sources": [
            {"name": "Kisan Call Centre (KCC) transcripts", "publisher": "Ministry of Agriculture & Farmers Welfare, GoI - data.gov.in (OGD licence)",
             "use": "intent labels, NER corpus, retrieval knowledge base", "size": f"{kcc.get('raw_records', 0):,} farmer calls"},
            {"name": "HingLID", "publisher": "Hindi-English code-mixed LID corpus (official train/test split)",
             "use": "token-level language identification", "size": f"{(lid.get('train_tokens', 0) + lid.get('test_tokens', 0)):,} tokens"},
            {"name": "Dakshina v1.0 (Hindi)", "publisher": "Google Research", "use": "neural transliteration",
             "size": f"{tl.get('train_examples', 0):,} training pairs"},
            {"name": "MASSIVE (hi-IN, en-US)", "publisher": "Amazon Science (CC BY 4.0)", "use": "greeting / weather / news / out-of-scope intents"},
            {"name": "PlantVillage", "publisher": "Hughes & Salathe (2015) - official colour split", "use": "leaf-disease classifier",
             "size": f"{dis.get('train_images', 0) + dis.get('val_images', 0) + dis.get('test_images', 0):,} images (with rice)"},
            {"name": "Indian rice leaf diseases", "publisher": "Project-AgML", "use": "rice blast, brown spot, BLB, tungro"},
            {"name": "Wikidata", "publisher": "Wikimedia (CC0)", "use": "crop names in 10 Indian languages"},
            {"name": "Scheme guidelines & myScheme", "publisher": "Official scheme portals, myScheme (GoI)", "use": "scheme cards and 865 state/central schemes"},
            {"name": "MSP decisions", "publisher": "Cabinet (CCEA) via DD News / All India Radio", "use": "Kharif 2026-27 and Rabi 2027-28 MSP"},
            {"name": "Open-Meteo, Agmarknet, Google News RSS", "publisher": "live APIs", "use": "weather + agromet advisories, mandi prices, farm news"},
        ],
        "corpus": {k: kcc.get(k) for k in ("raw_records", "labelled_records", "unique_labelled_queries", "states_covered", "districts_covered",
                                           "crops_covered", "year_range", "ner_sentences", "ner_entity_counts", "kb_passages", "kb_scripts", "kb_years")},
        "kb": kb,
        "ontology": onto,
        "schemes": {"cards": len(schemes.get("schemes", [])), "as_of": schemes.get("as_of"), "myscheme": kb.get("myScheme")},
        "models": {
            "lid": {"data": lid.get("data"), "test_tokens": lid.get("test_tokens"), "rows": [
                {"model": "Char n-gram Logistic Regression", "accuracy": r4(m(lid, "char_ngram_lr", "accuracy")), "macro_f1": r4(m(lid, "char_ngram_lr", "macro_f1"))},
                {"model": "CRF (char n-grams + context)  - deployed", "accuracy": r4(m(lid, "crf", "accuracy")), "macro_f1": r4(m(lid, "crf", "macro_f1"))},
                {"model": "MuRIL fine-tuned (1 epoch)", "accuracy": r4(m(lidm, "lid", "accuracy")), "macro_f1": r4(m(lidm, "lid", "macro_f1")),
                 "latency_ms": r4(lidm.get("latency_ms_per_query"))}]},
            "translit": {"data": tl.get("data"), "params": tl.get("params"), "rows": [
                {"model": "Rule-based romaniser", "direction": "Devanagari -> Roman", "top1": r4(m(tl, "rule_based_devanagari_to_roman", "top1_acc_any_attested")),
                 "cer": r4(m(tl, "rule_based_devanagari_to_roman", "cer_best_ref"))},
                {"model": "Char-level Transformer", "direction": "Devanagari -> Roman", "top1": r4(m(tl, "devanagari_to_roman", "top1_acc_any_attested")),
                 "cer": r4(m(tl, "devanagari_to_roman", "cer_best_ref"))},
                {"model": "Char-level Transformer", "direction": "Roman -> Devanagari", "top1": r4(m(tl, "roman_to_devanagari", "top1_acc")),
                 "top4": r4(m(tl, "roman_to_devanagari", "top4_acc")), "cer": r4(m(tl, "roman_to_devanagari", "cer"))}]},
            "intent": {"labels": ib.get("labels"), "train_size": ib.get("train_size"), "test_size": ib.get("test_size"), "rows": intent_rows,
                       "ensemble": {k: ens.get(k) for k in ("best_w_muril_on_dev", "dev_grid", "test_size", "muril_ms_per_query")} if ens else None,
                       "label_noise": {"flagged_rate": m(ib, "confident_learning", "flagged_rate"), "test_noise_estimate": ib.get("test_label_noise_estimate")}},
            "ner": {"rows": ner_rows, "gold": gold or None},
            "disease": {k: dis.get(k) for k in ("arch", "num_classes", "train_images", "val_images", "test_images", "test_accuracy",
                                                 "test_macro_f1", "test_weighted_f1", "epochs", "train_minutes")},
            "retrieval": ret,
            "generation": gen or None,
        },
    }
    # headline numbers for the website
    best_intent = max((r for r in intent_rows if r.get("accuracy")), key=lambda r: r["accuracy"], default={})
    summary["highlights"] = [
        {"value": kcc.get("raw_records"), "label": "real farmer calls analysed", "fmt": "int"},
        {"value": kb.get("total"), "label": "passages in the knowledge base", "fmt": "int"},
        {"value": kcc.get("districts_covered"), "label": "districts covered", "fmt": "int"},
        {"value": onto.get("aliases"), "label": "multilingual agri-terms in the ontology", "fmt": "int"},
        {"value": r4(m(lid, "crf", "accuracy")), "label": "token-level language-ID accuracy", "fmt": "pct"},
        {"value": best_intent.get("accuracy"), "label": f"intent accuracy ({best_intent.get('model', '')})", "fmt": "pct"},
        {"value": r4(dis.get("test_accuracy")), "label": f"leaf-disease accuracy on {dis.get('test_images', 0):,} test images", "fmt": "pct"},
        {"value": dis.get("num_classes"), "label": "crop-disease classes", "fmt": "int"},
    ]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    print("summary.json written:", len(json.dumps(summary)) // 1024, "KB")


if __name__ == "__main__":
    main()
