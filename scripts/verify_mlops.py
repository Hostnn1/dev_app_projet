"""Audit MLflow en lecture seule, plus parité des prédictions du registre."""

import csv, json, os, subprocess, sys
from collections import Counter
from pathlib import Path
import pandas as pd
from track import (
    client,
    catalog,
    inspect_package,
    check_files,
    mlflow,
    NAME,
    APPROVED,
    experiment,
    EXPORT,
)
from manifest import sha


def original(tag):
    code = """
import json,sys
from src.ml_service import Classifier,REGISTRY
from scripts.run_phase3 import FICTIONS
texts=[s for group in FICTIONS for s in group]
texts.append("XXXX My mortgage PAYMENT was charged twice! test@example.invalid https://example.invalid")
c=Classifier(REGISTRY[sys.argv[1]])
print(json.dumps(dict(classes=list(c.model.classes_),texts=texts,results=c.predict(texts,.60))))
"""
    return json.loads(
        subprocess.check_output([".venv-api/bin/python", "-c", code, tag])
    )


def registry(entries):
    results = {}
    for name, (tag, alias, file) in APPROVED.items():
        mv = client.get_model_version_by_alias(NAME, alias)
        run = next(r for r, p, _ in entries if p["name"] == name)
        assert mv.run_id == run.info.run_id and mv.tags["sha256"] == sha(file)
        signature = inspect_package(mv.run_id, tag, file)
        model = mlflow.pyfunc.load_model(f"models:/{NAME}@{alias}")
        sig = model.metadata.signature
        assert sig.inputs.input_names() == ["text"] and len(sig.outputs.inputs) == 8
        data = original(tag)
        assert len(data["classes"]) == 8
        got = model.predict(pd.DataFrame({"text": data["texts"]})).to_dict("records")
        gap = 0.0
        for row, expected in zip(got, data["results"], strict=True):
            assert (
                row["review"] == expected["review"]
                and row["version"] == expected["version"]
            )
            for i, p in enumerate(expected["top3"], 1):
                assert (
                    row[f"category_{i}"] == p["category"]
                    and p["category"] in data["classes"]
                )
                gap = max(gap, abs(row[f"score_{i}"] - p["score"]))
        assert gap < 1e-12
        results[alias] = dict(
            version=mv.version,
            signature=signature,
            run_id=mv.run_id,
            sha256=sha(file),
            max_score_gap=gap,
            examples=len(got),
            classes=len(data["classes"]),
            observed_top1=len({a["category_1"] for a in got}),
            sample_category=got[8]["category_1"],
            sample_score=got[8]["score_1"],
        )
    return results


def audit(full=True):
    rows = catalog()
    assert len(rows) == 53
    if EXPORT.exists():
        with EXPORT.open() as f:
            table = {row["import_id"]: row for row in csv.DictReader(f)}
        assert len(table) == len(rows)
        for run, p, _ in rows:
            item = table[run.data.tags["import_id"]]
            assert (
                item["run_id"] == run.info.run_id
                and json.loads(item["metrics"]) == p["metrics"]
                and json.loads(item["params"]) == p["params"]
            )
    if full:
        for run, p, _ in rows:
            check_files(run, p)
    return dict(
        runs=dict(Counter(experiment(p["group"]) for _, p, _ in rows)),
        registry=registry(rows),
    )


if __name__ == "__main__":
    assert __debug__
    print(json.dumps(audit(), indent=2, ensure_ascii=False))
