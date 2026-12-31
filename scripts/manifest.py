"""Inventaire des ressources de référence. Création explicite, jamais à l'import."""

from pathlib import Path
import hashlib, json, subprocess

FILE = Path("reports/artifacts_manifest.json")


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def resources():
    for pattern, kind, link in [
        ("data/raw/complaints.zip", "dataset", "01/02/03"),
        ("models/classifier.joblib", "baseline", "01/04"),
        ("models/experiments/phase3/*", "phase3", "02/03/04"),
        ("notebooks/0[1-3]*.ipynb", "notebook", "audit"),
        ("knowledge/*.md", "document", "05"),
        ("evaluation/*.json", "annotations", "05"),
        ("reports/results.json", "scores", "01"),
        ("reports/phase[1-6]*", "report", "phase"),
        ("reports/model_comparison.csv", "comparison", "02"),
        ("reports/rag_comparison.csv", "comparison", "05"),
        ("reports/figures/phase[2-6]/*.png", "figure", "phase"),
        ("src/*.py", "code", "inference"),
        ("scripts/phase3*.py", "code", "02/03"),
        ("scripts/run_phase3.py", "code", "02/03"),
        ("scripts/evaluate_rag.py", "code", "05"),
    ]:
        for p in sorted(Path(".").glob(pattern)):
            if p.is_file():
                relation = link
                if link == "phase":
                    n = str(p).split("phase")[-1][0]
                    relation = {
                        "1": "01",
                        "2": "01/02",
                        "3": "02/03",
                        "4": "04",
                        "5": "audit",
                        "6": "05",
                    }[n]
                if kind == "phase3" and p.suffix == ".joblib":
                    relation = "02/" + (
                        "LogisticRegression-CV" if p.stem == "candidate" else p.stem
                    )
                yield dict(
                    path=str(p),
                    type=kind,
                    bytes=p.stat().st_size,
                    sha256=sha(p),
                    versioning="DVC" if p.parts[0] in ("models", "data") else "Git",
                    mlflow=relation,
                )


def verify():
    data = json.loads(FILE.read_text())
    for row in data["resources"]:
        p = Path(row["path"])
        if p.stat().st_size != row["bytes"] or sha(p) != row["sha256"]:
            raise ValueError(f"Ressource modifiée {p}")
    return data


if __name__ == "__main__":
    import sys

    if "--create" in sys.argv:
        tag = subprocess.check_output(
            ["git", "rev-parse", "e72a2e1"], text=True
        ).strip()
        models = json.loads(Path("reports/phase6_results.json").read_text())[
            "fingerprints"
        ]["models"]
        with FILE.open("x") as stream:
            json.dump(
                dict(reference=tag, ollama=models, resources=list(resources())),
                stream,
                ensure_ascii=False,
                indent=2,
            )
            stream.write("\n")
    print(len(verify()["resources"]), "ressources conformes")
