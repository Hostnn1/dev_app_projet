"""Contrat d'import des résultats figés. Aucun ajustement ni accès aux textes."""

from pathlib import Path
import json, hashlib, unicodedata
from manifest import sha

EXPS = {
    6: (
        "Reproduction",
        "Restauration et ajustement logistique isolé de phase 7. Validation seule, sans nouvelle sélection.",
    ),
    1: (
        "Baseline",
        "Trois références de phase 1. Seul SGD-log possède des mesures historiques de test.",
    ),
    2: (
        "Model_Comparison",
        "16 configurations de phase 3 sur les mêmes 18 000 exemples de validation. Seul le choix figé a des scores de test.",
    ),
    3: (
        "Optimization",
        "15 profils de validation croisée sur l’entraînement. Chaque profil regroupe trois plis.",
    ),
    4: (
        "API_Benchmark",
        "Mesures séquentielles sur localhost, réclamations synthétiques, par longueur et taille de lot.",
    ),
    5: (
        "RAG_Evaluation",
        "Trois recherches sur 80 questions et un parcours génératif sur 40. La décision documentaire ne note pas le LLM.",
    ),
}
NAME = "ReclaML_Classifier"
APPROVED = {
    "SGD-log": ("sgd", "baseline", "models/classifier.joblib"),
    "LogisticRegression-CV": (
        "logistic",
        "champion",
        "models/experiments/phase3/candidate.joblib",
    ),
}
SOURCES = {1: "3ff233a", 3: "c46a1a8", 4: "58df21e", 6: "e72a2e1", 7: "e72a2e1"}
TRAIN_CLEAN = "9aa446882e30bafe3d06dbad21f3a17fdde3ec7678389a70f1553536d1abab36"


def read(name):
    return json.loads(Path("reports", name + ".json").read_text())


def serialized(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False)


def digest(data):
    return hashlib.sha256(serialized(data).encode()).hexdigest()


def slug(label):
    return (
        unicodedata.normalize("NFKD", label)
        .encode("ascii", "ignore")
        .decode()
        .lower()
        .replace(" ", "_")
        .replace("-", "_")
    )


def prefixed(values, prefix):
    return {prefix + k: v for k, v in values.items() if type(v) in (float, int)}


def scores(data, split, labels):
    m = prefixed(data, split + "_")
    m.update(prefixed(data.get("calibration", {}), split + "_"))
    for label in labels:
        for k, v in data["report"][label].items():
            m[split + "_" + slug(label) + "_" + slug(k)] = v
    return m


def plans():
    old = read("results")
    phase = read("phase3_results")
    common = dict(
        dataset_sha256=old["sha256"],
        dataset_version="Kaggle-" + old["sha256"][:12],
        seed=old["seed"],
        train=old["train"],
        validation=old["validation"],
        test=old["test"],
        python=old["python"],
        sklearn=old["sklearn"],
        preprocessing_sha256=TRAIN_CLEAN,
    )

    def plan(
        group, name, stage, kind, model, params, metrics, data, files=(), date=None
    ):
        tags = dict(
            project="ReclaML",
            phase=str(stage),
            source_commit=SOURCES[stage],
            kind=kind,
            algorithm=model,
            origin="Reproduction isolée" if stage == 7 else "Import historique",
            configuration=name,
        )
        if date:
            tags["campaign_at"] = date
        tags["source_file"] = {
            1: "results",
            3: "phase3_results",
            4: "phase4_benchmark",
            6: "phase6_results",
            7: "phase7_restoration",
        }[stage] + ".json"
        params = {
            k: (v if isinstance(v, str) else serialized(v)) for k, v in params.items()
        }
        bundle = {str(p): sha(p) for p in files}
        return dict(
            group=group,
            name=name,
            tags=tags,
            params=params,
            metrics=metrics,
            data=data,
            files=bundle,
        )

    for name, values in old["selection"].items():
        m = prefixed(values, "val_")
        args = dict(
            common,
            features=old["features"],
            min_df=4,
            max_features=45000,
            sublinear_tf=True,
            ngram_range=[1, 1],
        )
        args.update(
            {
                "Majorité": dict(strategy="most_frequent"),
                "ComplementNB": dict(alpha=0.1),
                "SGD-log": dict(
                    alpha=1e-5,
                    random_state=42,
                    max_iter=60,
                    tol=0.0001,
                    loss="log_loss",
                ),
            }[name]
        )
        if name == old["best"]:
            m.update(
                test_accuracy=old["scores"]["accuracy"],
                test_f1_macro=old["scores"]["macro avg"]["f1-score"],
            )
            args["artifact_sha256"] = old["model_sha256"]
        yield plan(
            1,
            name,
            1,
            "classification",
            name,
            args,
            m,
            values,
            ["reports/results.json", "src/train.py"] if name == old["best"] else [],
        )
    common.update(
        python=phase["python"],
        sklearn=phase["versions"]["scikit-learn"],
        sample_sha256=phase["audit"]["sample_sha256"],
    )
    for r in phase["runs"]:
        name = r["id"]
        params = {
            **common,
            **r["vectorizer"],
            **r["params"],
            "artifact_sha256": r["artifact"]["sha256"],
            "features": r["tfidf"]["features"],
        }
        m = scores(r["validation"], "val", phase["audit"]["labels"])
        m.update(
            fit_s=r["fit_s"],
            inference_ms=r["inference_ms"],
            model_bytes=r["artifact"]["bytes"],
        )
        m.update(prefixed(r["tfidf"], "tfidf_"))
        files = []
        data = {"run": r, "partitions": phase["audit"]["partitions"]}
        if name == phase["selection"]["candidate"]:
            m.update(scores(phase["test"], "test", phase["audit"]["labels"]))
            data["test"] = phase["test"]
            files = [
                "reports/model_comparison.csv",
                "reports/phase3_results.json",
                "reports/phase3_selection.json",
                *sorted(Path("reports/figures/phase3").glob("*.png")),
            ]
        yield plan(
            2,
            name,
            3,
            "classification",
            r["family"],
            params,
            m,
            data,
            files,
            phase["started"],
        )
    for cv in phase["cv"]:
        for i, profile in enumerate(cv["profiles"]):
            m = prefixed(profile, "cv_")
            m.update({f"fold_{j + 1}": s for j, s in enumerate(profile["folds"])})
            yield plan(
                3,
                f"{cv['family']} · profil {i + 1}",
                3,
                "cv",
                cv["family"],
                {
                    **common,
                    **profile["params"],
                    "selected": cv["best"] == i,
                    "folds": 3,
                },
                m,
                dict(
                    profile=profile,
                    fold_sha256=phase["fold_sha256"],
                    winner=cv["best"],
                    family_seconds=cv["elapsed_s"],
                ),
                date=phase["started"],
            )
    b = read("phase4_benchmark")
    for model in b["models"]:
        for i, row in enumerate(model["measurements"]):
            name = model["model"]
            params = dict(
                python=b["python"],
                sklearn=phase["versions"]["scikit-learn"],
                dataset_version="synthetic-http-v1",
                preprocessing_sha256=sha("src/preprocess.py"),
                **{
                    k: b[k]
                    for k in (
                        "machine",
                        "repeats",
                        "warmup",
                        "sequential",
                        "max_text",
                        "isolated_rpm",
                    )
                },
                version=model["version"],
                batch=row["batch"],
                characters=row["characters"],
            )
            files = (
                [
                    "reports/phase4_benchmark.json",
                    "reports/phase4_study.json",
                    *sorted(Path("reports/figures/phase4").glob("*.png")),
                ]
                if i == 0 and name == "logistic"
                else []
            )
            yield plan(
                4,
                f"{name} · {row['characters']} car. × {row['batch']}",
                4,
                "http",
                name,
                params,
                {**prefixed(model, ""), **row, "requests": b["repeats"]},
                row,
                files,
            )
    r = read("phase6_results")
    v = read("phase6_selection")
    info = read("phase6_models")
    params = dict(
        python=info["python"],
        ollama=info["ollama"],
        sklearn=r["fingerprints"]["versions"]["scikit-learn"],
        dataset_version="Noria-36",
        dataset_sha256=digest(r["fingerprints"]["files"]),
        preprocessing_sha256=sha("src/rag_index.py"),
        **{
            Path(k).stem + "_sha256": val
            for k, val in r["fingerprints"]["files"].items()
            if k.startswith(("evaluation", "knowledge"))
        },
        passages=read("ops/documents")["passages"],
        top_k=r["config"]["top_k"],
        questions_test=len(r["answers"]),
        questions_validation=len(v["validation"]["semantic"]["rows"]),
    )
    vector = dict(
        encoder=r["config"]["encoder"],
        dimensions=info["models"]["embed"]["dimension"],
        encoder_digest=info["models"]["embed"]["digest"],
    )
    for method, t in r["test"].items():
        val = v["validation"][method]
        p = dict(
            params,
            threshold=r["config"][method],
            selected=method == r["config"]["method"],
        )
        if method != "lexical":
            p.update(vector)
        if method == "hybrid":
            p.update(semantic_weight=0.7, lexical_weight=0.3)
        yield plan(
            5,
            "Recherche · " + method,
            6,
            "retrieval",
            method,
            p,
            {**prefixed(val["metrics"], "val_"), **prefixed(t["metrics"], "test_")},
            dict(validation=val, test=t),
            date=r["at"],
        )
    s = r["summary"]
    count = sum(a["exact_sources"] for a in r["answers"])
    assert [s["modes"][k] for k in ("rag", "extrait", "abstention")] == [
        17,
        9,
        14,
    ] and (s["valid"], s["citations"], count) == (30, 30, 33)
    cold, warm = read("phase6_latency")["calls"]
    assert not cold["resident_before"] and len(warm["resident_before"]) == 2
    m = {
        **prefixed(s, ""),
        **s["modes"],
        "document_decisions": count,
        "document_decision_rate": count / len(r["answers"]),
        "valid_citation_rate": s["valid"] / s["citations"],
        "cold_http_ms": cold["http_ms"],
        "warm_http_ms": warm["http_ms"],
    }
    files = [
        "reports/" + f
        for f in (
            "phase6_results.json",
            "phase6_selection.json",
            "phase6_models.json",
            "phase6_latency.json",
            "rag_comparison.csv",
            "phase6_review.csv",
        )
    ]
    yield plan(
        5,
        "Génération · Qwen2.5 3B",
        6,
        "generation",
        r["config"]["llm"],
        {
            **params,
            **vector,
            **r["config"],
            "seed": 42,
            "review": "IA sans note humaine",
            "generator_digest": info["models"]["generate"]["digest"],
        },
        m,
        s,
        files + sorted(Path("reports/figures/phase6").glob("*.png")),
        r["at"],
    )

    restore = read("phase7_restoration")
    fit = restore["refit"]
    winner = next(
        x for x in phase["runs"] if x["id"] == phase["selection"]["candidate"]
    )
    yield plan(
        6,
        "LogisticRegression · reproduction isolée",
        7,
        "verification_refit",
        "LogisticRegression",
        {
            **common,
            **winner["vectorizer"],
            **winner["params"],
            "artifact_sha256": fit["sha256"],
            "source_tree": restore["tree"],
            "approved": False,
        },
        {
            **prefixed(fit, ""),
            "files_restored": restore["matched"],
            "restored_bytes": restore["bytes"],
        },
        restore,
        ["reports/phase7_restoration.json", "params.yaml", "dvc.lock"],
        restore["at"],
    )
