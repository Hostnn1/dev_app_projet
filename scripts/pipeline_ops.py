"""Étapes de vérification DVC. Le seul ajustement possible exige une copie isolée."""

import json, sys
from pathlib import Path
from time import perf_counter
import yaml
import numpy as np
from threadpoolctl import threadpool_limits

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from manifest import sha
from scripts.phase3_ml import load_data, metrics, write
from src.ml_service import Classifier, REGISTRY

OUT = Path("reports/ops")
PARAMS = yaml.safe_load(Path("params.yaml").read_text())


def read(name):
    return json.loads(Path(name).read_text())


def dataset():
    path = Path("data/raw/complaints.zip")
    digest = sha(path)
    assert digest == read("reports/results.json")["sha256"]
    return dict(sha256=digest, bytes=path.stat().st_size)


def classification():
    from scripts.run_phase3 import verify

    verify()
    rows = {}
    for name, meta in REGISTRY.items():
        engine = Classifier(meta)
        if name == "logistic":
            for key, value in PARAMS["classifier"].items():
                assert engine.model.get_params()[key] == value
            for key, value in PARAMS["tfidf"].items():
                actual = engine.vectorizer.get_params()[key]
                assert actual == (tuple(value) if isinstance(value, list) else value)
                if key == "max_df":
                    assert type(value) is type(actual)
        rows[name] = dict(
            sha256=meta.digest,
            features=meta.features,
            classes=list(engine.model.classes_),
        )
    return rows


def validation(refit=False):
    d = read("reports/phase3_results.json")
    cfg = PARAMS["data"]
    parts, audit = load_data()
    assert all(d["audit"][k] == v for k, v in audit.items())
    sizes = [len(parts[key][0]) for key in ("train", "validation", "test")]
    assert cfg["seed"] == audit["seed"] and sizes == [
        round(cfg["sample"] * x) for x in cfg["ratios"]
    ]
    x, y = parts["validation"]
    original = Classifier(REGISTRY["logistic"])
    vec, clf = original.vectorizer, original.model
    extra = {}
    if refit:
        import joblib
        from sklearn.linear_model import LogisticRegression
        from sklearn.feature_extraction.text import TfidfVectorizer

        target = Path(".reproduction")
        if not (target / "isolated").is_file():
            raise RuntimeError("Utiliser restore_ops.py --fit")
        tf = dict(PARAMS["tfidf"])
        tf["ngram_range"] = tuple(tf["ngram_range"])
        vec = TfidfVectorizer(**tf)
        clf = LogisticRegression(**PARAMS["classifier"])
        train, labels = parts["train"]
        start = perf_counter()
        with threadpool_limits(1):
            clf.fit(vec.fit_transform(train), labels)
        extra["fit_with_tfidf_s"] = perf_counter() - start
        path = target / "refit.joblib"
        with path.open("xb") as f:
            joblib.dump((vec, clf), f, compress=3)
        extra["sha256"] = sha(path)
        extra["same_bytes"] = sha(path) == original.meta.digest
        before = original.model.predict_proba(original.vectorizer.transform(x))
        after = clf.predict_proba(vec.transform(x))
        extra["max_probability_gap"] = float(np.max(np.abs(before - after)))
        extra["different_labels"] = int((before.argmax(1) != after.argmax(1)).sum())
    scores = metrics(y, clf.predict(vec.transform(x)))
    expected = next(r for r in d["runs"] if r["id"] == d["selection"]["candidate"])[
        "validation"
    ]
    for k, v in scores.items():
        if isinstance(v, float):
            extra[k + "_delta"] = float(v - expected[k])
            if not refit:
                assert abs(extra[k + "_delta"]) < 1e-12
    return dict(
        validation_accuracy=scores["accuracy"],
        validation_f1_macro=scores["f1_macro"],
        sizes=sizes,
        sha256_sample=audit["sample_sha256"],
        **extra,
    )


def documents():
    from verify_phase6 import verify
    from src.rag_index import load

    verify()
    d = read("reports/phase6_results.json")
    assert d["config"] == PARAMS["rag"]
    return dict(
        passages=len(load()),
        decisions=sum(i["exact_sources"] for i in d["answers"]),
        questions=len(d["answers"]),
        valid=d["summary"]["valid"],
    )


def export():
    p = read(OUT / "partitions.json")
    r = read(OUT / "documents.json")
    return dict(
        validation_f1_macro=p["validation_f1_macro"],
        validation_accuracy=p["validation_accuracy"],
        rag_document_decisions=r["decisions"] / r["questions"],
        valid_citations=r["valid"],
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Les assertions doivent être actives")
    step = sys.argv[1]
    if step == "refit":
        write(Path(".reproduction/refit.json"), validation(True))
    else:
        result = dict(
            dataset=dataset,
            classification=classification,
            partitions=validation,
            documents=documents,
            metrics=export,
        )[step]()
        OUT.mkdir(exist_ok=True)
        write(OUT / (step + ".json"), result)
