"""Contrôle des 53 imports sur les fichiers distribués, sans MLflow ni corpus."""
from pathlib import Path
from collections import Counter
import csv
import json
import hashlib
from ops_runs import plans, digest, EXPS

def check():
    with Path("reports/mlflow_runs.csv").open(encoding="utf8") as stream:
        rows = list(csv.DictReader(stream))
    expected = {digest(item): item for item in plans()}
    assert len(expected) == len(rows) == len({r["import_id"] for r in rows}) == 53
    assert Counter(r["experiment"] for r in rows) == json.loads(
        Path("reports/phase7_verification.json").read_text())["runs"]
    for row in rows:
        item = expected[row["import_id"]]
        group = item["group"]
        assert row["experiment"] == f"ReclaML_{group:02d}_{EXPS[group][0]}"
        assert row["name"] == item["name"]
        assert json.loads(row["params"]) == item["params"]
        assert json.loads(row["metrics"]) == item["metrics"]
    entries = json.loads(Path("reports/artifacts_manifest.json").read_text())["resources"]
    total = 0
    for row in entries:
        p = Path(row["path"])
        if row["versioning"] == "DVC":
            if p.name not in {"classifier.joblib", "candidate.joblib"}:
                continue
            p = Path("distribution") / p.name
        assert p.stat().st_size == row["bytes"]
        assert hashlib.sha256(p.read_bytes()).hexdigest() == row["sha256"], p
        total += 1
    print(f"6 expériences, 53 identités, paramètres et métriques conformes. {total} ressources vérifiées.")

if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Relancer Python sans optimisation.")
    check()
