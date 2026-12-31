"""Expériences isolées. Les fonctions de comparaison ne reçoivent jamais le test."""
import hashlib
import json
import platform
import sys
import warnings
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import version
from itertools import combinations
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
from scipy.sparse import issparse
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.metrics import balanced_accuracy_score, classification_report, confusion_matrix, log_loss
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.naive_bayes import ComplementNB, MultinomialNB
from sklearn.svm import LinearSVC
from threadpoolctl import threadpool_limits

from src.train import RAW, GROUPS, LIMIT, SEED, dataset

DIR = Path("models/experiments/phase3")
REFERENCE = Path("models/classifier.joblib")
HISTORY = Path("reports/results.json")
EXPECTED = {
    RAW: "a2ee5d14aae1dba483e70ae94a96af7f401a09fb1011028f44bc59a32138f453",
    REFERENCE: "c59f63846f98526afd1951d7364e4979876e8a95132047fb3b9660423b1ae924",
    HISTORY: "156149a0e399f5079d17a93c2cdfb9ab435e80ab06876078f10684b7d2469f15",
}
LABELS = sorted(GROUPS)
MINOR = [LABELS[i] for i in (0, 7, 5)]
BASE = dict(min_df=4, max_features=45000, sublinear_tf=True, ngram_range=(1, 1))
FAMILIES = ["Dummy", "MultinomialNB", "ComplementNB", "LogisticRegression", "SGD", "LinearSVC"]


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check_reference():
    if sys.version_info[:2] != (3, 14) or version("scikit-learn") != "1.9.0":
        raise RuntimeError("Python 3.14 et scikit-learn 1.9.0 nécessaires")
    for path, expected in EXPECTED.items():
        if sha(path) != expected:
            raise ValueError(f"Référence modifiée : {path}")
    assert (SEED, LIMIT) == (42, 120000)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False,
                               default=lambda v: v.item() if isinstance(v, np.generic) else str(v))
                    + "\n", encoding="utf-8")


def digest_pairs(x, y):
    """Une seule empreinte ordonnée par ensemble, avec délimitation non ambiguë."""
    h = hashlib.sha256()
    for pair in zip(x, y, strict=True):
        h.update((json.dumps(pair, ensure_ascii=False, separators=(",", ":"))+"\n").encode())
    return h.hexdigest()


def partitions(x, y):
    tr, rest, yt, yr = train_test_split(x, y, test_size=.3, stratify=y, random_state=SEED)
    va, te, yv, ye = train_test_split(rest, yr, test_size=.5, stratify=yr, random_state=SEED)
    parts = {"train": (tr, yt), "validation": (va, yv), "test": (te, ye)}
    if len(set(x)) != len(x) or any(set(a).intersection(b)
                                    for (a, _), (b, _) in combinations(parts.values(), 2)):
        raise ValueError("Textes répétés")
    return parts


def load_data():
    check_reference()
    historical = json.loads(HISTORY.read_text())
    x, y, counts, products = dataset()
    assert counts == historical["counts"] and products == historical["products"]
    assert counts["eligible"] == 358785 and len(x) == LIMIT
    parts = partitions(x, y)
    info = {}
    for name, (texts, targets) in parts.items():
        assert len(texts) == historical[name] and Counter(targets) == historical["splits"][name]
        info[name] = dict(n=len(texts), classes=Counter(targets), sha256=digest_pairs(texts, targets))
    audit = dict(counts=counts, sample_sha256=digest_pairs(x, y), partitions=info,
                 seed=SEED, labels=LABELS, overlaps=[0, 0, 0],
                 reference={str(k): v for k, v in EXPECTED.items()})
    print("Partitions vérifiées", [v["n"] for v in info.values()], flush=True)
    return parts, audit


def estimator(name, weight=None):
    return {
        "Dummy": DummyClassifier(strategy="most_frequent"),
        "MultinomialNB": MultinomialNB(alpha=.1),
        "ComplementNB": ComplementNB(alpha=.1),
        "LogisticRegression": LogisticRegression(C=1., max_iter=300, random_state=SEED,
                                                  class_weight=weight),
        "SGD": SGDClassifier(loss="log_loss", alpha=1e-5, random_state=SEED,
                             max_iter=60, tol=1e-4, class_weight=weight),
        "LinearSVC": LinearSVC(C=1., random_state=SEED, max_iter=5000, class_weight=weight),
    }[name]


def metrics(y, pred, classes=LABELS):
    rep = classification_report(y, pred, labels=classes, output_dict=True, zero_division=0)
    macro = rep["macro avg"]
    cm = confusion_matrix(y, pred, labels=classes)
    return dict(accuracy=rep["accuracy"], balanced_accuracy=balanced_accuracy_score(y, pred),
                precision_macro=macro["precision"], recall_macro=macro["recall"],
                f1_macro=macro["f1-score"], f1_weighted=rep["weighted avg"]["f1-score"],
                report=rep, matrix=cm.tolist(),
                normalized=(cm / np.maximum(cm.sum(axis=1, keepdims=True), 1)).tolist())


def calibration(y, proba, classes=LABELS):
    """ECE sur la classe la mieux notée, avec dix intervalles de largeur 0,1."""
    assert np.allclose(proba.sum(axis=1), 1) and np.all((proba >= 0) & (proba <= 1))
    score = proba.max(axis=1)
    hit = np.asarray(classes)[proba.argmax(axis=1)] == np.asarray(y)
    bins = np.minimum((score*10).astype(int), 9)
    curve = []
    for i in range(10):
        mask = bins == i
        if mask.any():
            curve.append(dict(bin=i, n=int(mask.sum()), confidence=score[mask].mean(),
                              observed=hit[mask].mean()))
    ece = sum(abs(b["confidence"]-b["observed"])*b["n"] for b in curve) / len(y)
    return dict(ece=ece, log_loss=log_loss(y, proba, labels=classes), curve=curve)


def vectorize(x, val, params):
    vec = TfidfVectorizer(**params)
    start = perf_counter()
    a = vec.fit_transform(x)
    elapsed = perf_counter() - start
    start = perf_counter()
    b = vec.transform(val)
    assert issparse(a) and issparse(b)
    return vec, a, b, dict(fit_s=elapsed, transform_s=perf_counter()-start, features=a.shape[1],
                           nnz=a.nnz, shape=list(a.shape), density=a.nnz/(a.shape[0]*a.shape[1]),
                           csr_bytes=a.data.nbytes+a.indptr.nbytes+a.indices.nbytes)


def save_and_check(path, vec, model, b):
    joblib.dump((vec, model), path, compress=3)
    v, m = joblib.load(path)
    assert v.vocabulary_ == vec.vocabulary_ and np.array_equal(v.idf_, vec.idf_)
    assert list(m.classes_) == LABELS
    assert np.array_equal(m.predict(b[:50]), model.predict(b[:50]))
    if hasattr(m, "predict_proba"):
        assert np.allclose(m.predict_proba(b[:50]), model.predict_proba(b[:50]))
    return dict(path=str(path), sha256=sha(path), bytes=path.stat().st_size)


def record(name, family, vec, model, b, yv, timing, fit_s, notices, params=None):
    # Le lot est déjà vectorisé. Un passage de chauffe puis cinq mesures.
    pred = model.predict(b)
    durations = []
    for _ in range(5):
        start = perf_counter()
        model.predict(b)
        durations.append(perf_counter()-start)
    scores = metrics(yv, pred)
    if hasattr(model, "predict_proba"):
        probs = model.predict_proba(b)
        scores["calibration"] = calibration(yv, probs)
        assert np.array_equal(model.classes_[probs.argmax(axis=1)], pred)
    artifact = save_and_check(DIR / (name+".joblib"), vec, model, b)
    row = dict(id=name, family=family, vectorizer=vec.get_params(deep=False),
               params=params or model.get_params(deep=False), tfidf=timing, fit_s=fit_s,
               inference_ms=1000*np.median(durations), repeats_s=durations,
               warnings=notices, artifact=artifact, validation=scores)
    print(name, round(scores["f1_macro"], 6), round(fit_s, 3), "s", notices, flush=True)
    return row


def train_one(name, family, model, vec, a, b, y, yv, timing):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        start = perf_counter()
        model.fit(a, y)
        fit_s = perf_counter()-start
    return record(name, family, vec, model, b, yv, timing, fit_s,
                  sorted({w.category.__name__ for w in caught}))


def initial(train, validation, audit):
    x, y = train
    xv, yv = validation
    ref = json.loads(HISTORY.read_text())
    old_vec, old_model = joblib.load(REFERENCE)
    data = dict(audit=audit, started=timestamp(), runs=[],
                versions={p: version(p) for p in ("numpy", "scipy", "scikit-learn", "joblib",
                          "threadpoolctl", "matplotlib", "seaborn", "pandas", "nbclient", "nbformat")},
                python=platform.python_version(), machine=platform.machine(),
                system=platform.system(), historical_validation=ref["selection"]["SGD-log"])
    configs = [("base", BASE), ("uni10", dict(BASE, max_features=10000)),
               ("bi45", dict(BASE, ngram_range=(1, 2))),
               ("bi90", dict(BASE, ngram_range=(1, 2), max_features=90000))]
    for kind, params in configs:
        vec, a, b, timing = vectorize(x, xv, params)
        if kind == "base":
            assert old_vec.vocabulary_ == vec.vocabulary_ and np.array_equal(old_vec.idf_, vec.idf_)
            historical = metrics(yv, old_model.predict(b))
            assert all(np.isclose(historical[k], v) for k, v in data["historical_validation"].items())
            audit["historical_train_only_vocabulary_and_idf_equal"] = True
            tasks = [(f, f, None) for f in FAMILIES]
            tasks.extend((f+"-balanced", f, "balanced") for f in FAMILIES[3:])
        else:
            tasks = [("SGD-"+kind, "SGD", None)]
        for name, family, weight in tasks:
            row = train_one(name, family, estimator(family, weight), vec, a, b, y, yv, timing)
            if name == "SGD":
                assert row["validation"]["matrix"] == historical["matrix"]
            data["runs"].append(row)
            write(DIR/"progress.json", data)
        del a, b
    return data


def baseline():
    DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    if (DIR/"selection.json").exists():
        raise RuntimeError("Sélection déjà figée")
    start = perf_counter()
    parts, audit = load_data()
    with threadpool_limits(limits=1):
        data = initial(parts["train"], parts["validation"], audit)
    data["baseline_s"] = perf_counter()-start
    write(DIR/"baseline.json", data)
