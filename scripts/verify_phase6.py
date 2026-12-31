"""Vérification hors ligne des preuves conservées sans inférence ni modification."""

import csv
import json
from hashlib import sha256
from math import isclose
from pathlib import Path
from statistics import mean

from evaluate_rag import ROOT, REPORT, LOCK, METHODS, read, metrics, DOCS


def verify():
    lock = json.loads(LOCK.read_text())
    result = json.loads((REPORT / "phase6_results.json").read_text())
    assert lock["at"] < result["at"]
    assert sha256(LOCK.read_bytes()).hexdigest() == result["selection_sha256"]
    assert (
        lock["fingerprints"] == result["fingerprints"]
        and lock["config"] == result["config"]
    )
    for f, digest in lock["fingerprints"]["files"].items():
        assert sha256((ROOT / f).read_bytes()).hexdigest() == digest, f
    for model in json.loads((REPORT / "phase6_models.json").read_text())[
        "models"
    ].values():
        assert model["digest"] == lock["fingerprints"]["models"][model["name"]]
    with (REPORT / "rag_comparison.csv").open() as f:
        table = {(r["split"], r["method"]): r for r in csv.DictReader(f)}
    assert len(table) == 6
    dev, test = read("validation"), read("test")
    assert not set(i["question"] for i in dev) & set(i["question"] for i in test)
    for split, items, source in [("validation", dev, lock), ("test", test, result)]:
        for method in METHODS:
            record = source[split][method]
            rows = record["rows"]
            for item, row in zip(items, rows, strict=True):
                assert item["id"] == row["id"] and item["sources"] == row["truth"]
                truth = set(row["truth"])
                if truth:
                    for k in (1, 2, 3):
                        assert row[f"hit{k}"] == bool(
                            truth.intersection(row["top3"][:k])
                        )
                    assert row["recall3"] == len(truth.intersection(row["top3"])) / len(
                        truth
                    )
            scores = metrics([dict(r) for r in rows], lock["config"][method])
            for k, v in scores.items():
                assert isclose(v, record["metrics"][k]) and isclose(
                    v, float(table[split, method][k])
                )
            if split == "validation":
                assert (
                    max(record["grid"], key=lambda m: (m["objective"], m["threshold"]))
                    == record["metrics"]
                )
    assert lock["config"]["method"] == max(
        METHODS,
        key=lambda m: tuple(
            lock["validation"][m]["metrics"][k] for k in ("objective", "recall3", "rr")
        ),
    )
    articles = {d["section"]: d["excerpt"] for d in DOCS}
    answers = result["answers"]
    summary = result["summary"]
    for item, answer in zip(test, answers, strict=True):
        assert answer["id"] == item["id"]
        assert (answer["mode"] == "abstention") == (not answer["refs"])
        assert answer["exact_sources"] == (set(answer["refs"]) == set(item["sources"]))
        assert answer["valid_citations"] == len(answer["refs"])
        original = "\n\n".join(articles[ref] for ref in answer["refs"])
        if answer["mode"] == "extrait":
            assert answer["text"] == original
        if answer["mode"] == "rag":
            assert answer["generation_ms"] > 0 and answer["text"] != original
    for mode, n in summary["modes"].items():
        assert n == sum(a["mode"] == mode for a in answers)
    for kind in ("search_ms", "generation_ms", "total_ms"):
        assert isclose(
            mean(a[kind] for a in answers if a[kind] is not None), summary[kind]
        )
    with (REPORT / "phase6_review.csv").open() as f:
        reviewed = list(csv.DictReader(f))
    assert [a["id"] for a in answers if a["mode"] == "rag"] == [
        r["id"] for r in reviewed
    ]
    nb = json.loads((ROOT / "notebooks/03_RAG_Assistant_Evaluation.ipynb").read_text())
    cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
    assert [c["execution_count"] for c in cells] == list(range(1, len(cells) + 1))
    outputs = [o for c in cells for o in c["outputs"]]
    assert all(o["output_type"] != "error" for o in outputs)
    assert sum("image/png" in o.get("data", {}) for o in outputs) == 10
    print(
        f"Empreintes et métriques cohérentes • {len(dev) + len(test)} cas • {len(reviewed)} synthèses relues • {len(cells)} cellules exécutées"
    )


if __name__ == "__main__":
    verify()
