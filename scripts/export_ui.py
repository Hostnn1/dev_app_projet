"""Exporter uniquement les agrégats nécessaires à la page Performances."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"


def aggregates():
    p = json.loads((REPORTS / "phase3_results.json").read_text())
    study = json.loads((REPORTS / "phase4_study.json").read_text())
    assert study["model_sha256"] == p["selection"]["sha256"]
    assert study["validation"] == p["audit"]["partitions"]["validation"]
    with (REPORTS / "model_comparison.csv").open(newline="") as stream:
        rows = {
            r["id"]: r for r in csv.DictReader(stream) if r["split"] == "validation"
        }
    runs = {r["id"]: r for r in p["runs"]}

    def validation(name):
        scores = {k: float(rows[name][k]) for k in ("accuracy", "f1_macro")}
        assert scores == {k: runs[name]["validation"][k] for k in scores}
        return scores

    algorithms = [
        "Dummy",
        "MultinomialNB",
        "ComplementNB",
        "SGD",
        "LinearSVC",
        "LogisticRegression",
    ]
    comparison = []
    for name in algorithms:
        item = {"name": name, "base": validation(name)}
        cv = name + "-CV"
        if cv in runs:
            run = runs[cv]
            param = "alpha" if name == "SGD" else "C"
            item.update(
                tuned=validation(cv),
                param=param,
                value=float(run["params"][param]),
                features=int(run["vectorizer"]["max_features"]),
            )
        comparison.append(item)
    labels = p["audit"]["labels"]
    test = p["test"]
    old = p["historical_test"]
    assert len(labels) == 8 and sum(map(sum, test["matrix"])) == 18000
    return {
        "comparison": comparison,
        "classes": [
            dict(
                label=k,
                **{
                    m: test["report"][k][m]
                    for m in ("precision", "recall", "f1-score", "support")
                },
            )
            for k in labels
        ],
        "matrix": test["matrix"],
        "historical": [
            {
                "name": "SGD historique",
                "accuracy": old["accuracy"],
                "f1_macro": old["macro avg"]["f1-score"],
            },
            {
                "name": "Logistique optimisée",
                "accuracy": test["accuracy"],
                "f1_macro": test["f1_macro"],
            },
        ],
        "thresholds": [
            {k: t[k] for k in ("threshold", "coverage", "accuracy", "review", "errors")}
            for t in study["thresholds"]
        ],
    }


if __name__ == "__main__":
    (ROOT / "web/science.json").write_text(
        json.dumps(aggregates(), indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    )
