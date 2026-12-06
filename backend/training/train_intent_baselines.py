"""Classical intent classifiers + confident-learning label cleaning.

Data: KCC queries with agent-assigned QueryType (prepare_kcc.py) + MASSIVE weather/news/greeting/
out-of-scope utterances (prepare_massive.py). Labels in KCC are noisy (agents pick a category in a
hurry), so we estimate and prune label errors with confident learning (Northcutt et al., JAIR 2021):
  1. out-of-fold predicted probabilities from 5-fold cross-validation
  2. per-class thresholds t_j = mean p(j | x) over examples labelled j
  3. confident joint C[i][j]; prune the C[i][j] examples with the largest margin p_j - p_i
Models: Multinomial NB, Logistic Regression, Linear SVM on word(1-2)+char(2-5) TF-IDF.
The pruned training set is written to intent_train_clean.jsonl and used by train_nlu.py.
"""
from __future__ import annotations

import json
import pickle
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.config import CACHE_DIR, MODELS_DIR  # noqa: E402

D = CACHE_DIR / "kcc"
OUT = MODELS_DIR / "intent_baselines"


def load(split):
    rows = []
    for name in (f"intent_{split}.jsonl", f"massive_{split}.jsonl"):
        p = D / name
        if p.exists():
            rows += [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    return rows


def features():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.pipeline import FeatureUnion

    return FeatureUnion([
        ("w", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=2, sublinear_tf=True, max_features=200_000,
                              token_pattern=r"(?u)\b\w[\w\-:%]*\b")),
        ("c", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=3, sublinear_tf=True, max_features=300_000)),
    ])


def evaluate(y, p, labels):
    from sklearn.metrics import accuracy_score, classification_report, f1_score

    rep = classification_report(y, p, labels=labels, output_dict=True, zero_division=0)
    return {"accuracy": accuracy_score(y, p), "macro_f1": f1_score(y, p, labels=labels, average="macro", zero_division=0),
            "weighted_f1": f1_score(y, p, labels=labels, average="weighted", zero_division=0),
            "per_class": {l: {k: rep[l][k] for k in ("precision", "recall", "f1-score", "support")} for l in labels}}


def confident_learning(X, y, labels, folds=5):
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import StratifiedKFold

    yi = np.array([labels.index(v) for v in y])
    probs = np.zeros((len(y), len(labels)))
    for tr, te in StratifiedKFold(folds, shuffle=True, random_state=0).split(X, yi):
        m = LogisticRegression(C=4.0, max_iter=400, solver="saga")
        m.fit(X[tr], yi[tr])
        probs[te] = m.predict_proba(X[te])
    thr = np.array([probs[yi == j, j].mean() if (yi == j).any() else 1.0 for j in range(len(labels))])
    above = probs >= thr[None, :]
    conf = np.where(above.any(1), np.argmax(np.where(above, probs, -1), 1), -1)
    K = len(labels)
    C = np.zeros((K, K), dtype=int)
    for i, j in zip(yi, conf):
        if j >= 0:
            C[i, j] += 1
    remove = np.zeros(len(y), dtype=bool)
    for i in range(K):
        for j in range(K):
            if i == j or C[i, j] == 0:
                continue
            idx = np.where((yi == i) & (conf == j))[0]
            margin = probs[idx, j] - probs[idx, i]
            remove[idx[np.argsort(-margin)[: C[i, j]]]] = True
    return remove, probs, C, thr


def main():
    from sklearn.linear_model import LogisticRegression
    from sklearn.naive_bayes import ComplementNB
    from sklearn.svm import LinearSVC

    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    train, dev, test = load("train"), load("dev"), load("test")
    labels = sorted({r["intent"] for r in train})
    print("labels", labels, "train", len(train), "test", len(test), flush=True)
    feats = features()
    Xtr = feats.fit_transform([r["text"] for r in train])
    Xte = feats.transform([r["text"] for r in test])
    ytr, yte = [r["intent"] for r in train], [r["intent"] for r in test]
    res = {"labels": labels, "train_size": len(train), "test_size": len(test),
           "train_distribution": dict(Counter(ytr)), "test_distribution": dict(Counter(yte))}

    models = {
        "complement_nb": ComplementNB(alpha=0.3),
        "logistic_regression": LogisticRegression(C=4.0, max_iter=500, solver="saga"),
        "linear_svm": LinearSVC(C=0.5),
    }
    for name, m in models.items():
        t1 = time.time()
        m.fit(Xtr, ytr)
        res[name] = evaluate(yte, list(m.predict(Xte)), labels)
        res[name]["train_seconds"] = time.time() - t1
        print(name, f"acc={res[name]['accuracy']:.4f} macroF1={res[name]['macro_f1']:.4f}", flush=True)

    # ---- confident learning on the training set
    remove, probs, C, thr = confident_learning(Xtr, ytr, labels)
    res["confident_learning"] = {"flagged": int(remove.sum()), "flagged_rate": float(remove.mean()),
                                 "confident_joint": C.tolist(), "thresholds": thr.tolist(),
                                 "flagged_by_given_label": dict(Counter(np.array(ytr)[remove]))}
    examples = []
    for k in np.where(remove)[0][:60]:
        examples.append({"text": train[k]["text"], "given": ytr[k], "suggested": labels[int(np.argmax(probs[k]))],
                         "p_suggested": float(np.max(probs[k]))})
    res["confident_learning"]["examples"] = examples
    keep = [r for r, rm in zip(train, remove) if not rm]
    with open(D / "intent_train_clean.jsonl", "w", encoding="utf-8") as f:
        for r in keep:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    Xk = feats.transform([r["text"] for r in keep])
    m = LogisticRegression(C=4.0, max_iter=500, solver="saga")
    m.fit(Xk, [r["intent"] for r in keep])
    res["logistic_regression_cleaned"] = evaluate(yte, list(m.predict(Xte)), labels)
    print("LR cleaned", f"acc={res['logistic_regression_cleaned']['accuracy']:.4f}", flush=True)
    # agreement subset: test items whose given label equals the cleaned model's confident label are
    # likely correctly labelled; we also report accuracy there to separate model error from label noise
    pte = m.predict_proba(Xte)
    thr_idx = {l: i for i, l in enumerate(m.classes_)}
    conf_te = [m.classes_[int(np.argmax(p))] for p in pte]
    res["test_label_noise_estimate"] = float(np.mean([c != g and pte[i].max() > 0.9 for i, (c, g) in enumerate(zip(conf_te, yte))]))
    with open(OUT / "tfidf_lr_clean.pkl", "wb") as f:
        pickle.dump({"features": feats, "model": m, "labels": list(m.classes_)}, f)
    res["minutes"] = (time.time() - t0) / 60
    (OUT / "metrics.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print("done", f"{res['minutes']:.1f} min")
    del thr_idx


if __name__ == "__main__":
    main()
