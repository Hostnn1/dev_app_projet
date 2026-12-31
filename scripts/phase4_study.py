"""Étudier la couverture sans ajustement ni inférence sur le test historique."""

import csv
import io
import json
import sys
import zipfile
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.phase3_ml import MINOR, RAW, load_data, sha


def lengths():
    limits = (6000, 10000, 15000)
    with zipfile.ZipFile(RAW) as archive, archive.open("rows.csv") as stream:
        rows = csv.reader(io.TextIOWrapper(stream, encoding="utf-8-sig", newline=""))
        i = next(rows).index("Consumer complaint narrative")
        sizes = np.fromiter((len(r[i].strip()) for r in rows), dtype=int)
    sizes = sizes[sizes > 0]
    return dict(
        nonempty=len(sizes),
        under15=int((sizes < 15).sum()),
        limits=[
            dict(
                limit=k,
                over=int((sizes > k).sum()),
                accepted=int(((sizes >= 15) & (sizes <= k)).sum()),
            )
            for k in limits
        ],
    )


def summarize(mask, accepted, correct):
    yes = mask & accepted
    total = int(mask.sum())
    n = int(yes.sum())
    errors = int((yes & ~correct).sum())
    return dict(
        n=total,
        accepted=n,
        review=total - n,
        coverage=n / total,
        review_rate=1 - n / total,
        errors=errors,
        accuracy=1 - errors / n if n else None,
    )


def main():
    parts, audit = load_data()
    x, y = parts["validation"]
    del parts
    ref = json.loads(Path("reports/phase3_results.json").read_text())
    assert audit["partitions"] == ref["audit"]["partitions"]
    assert audit["sample_sha256"] == ref["audit"]["sample_sha256"]
    path = Path("models/experiments/phase3/candidate.joblib")
    assert sha(path) == ref["selection"]["sha256"]
    vec, model = joblib.load(path)
    rows = vec.transform(x)
    probs = model.predict_proba(rows)
    targets = np.asarray(y)
    correct = model.classes_[probs.argmax(1)] == targets
    assert np.isclose(
        correct.mean(),
        next(r for r in ref["runs"] if r["id"] == ref["selection"]["candidate"])["validation"][
            "accuracy"
        ],
    )
    eligible = (np.diff(rows.indptr) >= 2) & np.array([len(t) >= 15 for t in x])
    results = []
    for threshold in (0.5, 0.6, 0.7, 0.75, 0.8, 0.9):
        accepted = (probs.max(1) >= threshold) & eligible
        results.append(
            dict(
                threshold=threshold,
                **summarize(np.ones(len(y), bool), accepted, correct),
                minority={k: summarize(targets == k, accepted, correct) for k in MINOR},
            )
        )
    study = dict(
        model_sha256=sha(path),
        validation=audit["partitions"]["validation"],
        unusable=int((~eligible).sum()),
        lengths=lengths(),
        thresholds=results,
    )
    Path("reports/phase4_study.json").write_text(
        json.dumps(study, indent=2, ensure_ascii=False) + "\n"
    )
    print(study["lengths"], "Non exploitables", study["unusable"])
    for r in results:
        print(
            r["threshold"],
            r["accepted"],
            r["review"],
            r["accuracy"],
            r["errors"],
            [round(s["coverage"], 4) for s in r["minority"].values()],
        )


if __name__ == "__main__":
    main()
