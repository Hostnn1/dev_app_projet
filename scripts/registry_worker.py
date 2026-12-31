"""Inférence isolée par l'interpréteur de l'application, sans lecture de .env."""

import json, sys
from dataclasses import replace
from pathlib import Path

if __name__ == "__main__":
    if sys.version_info[:2] != (3, 14):
        raise RuntimeError("Python 3.14 requis")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from src.ml_service import Classifier, REGISTRY

    tag, path = sys.argv[1:]
    engine = Classifier(replace(REGISTRY[tag], path=Path(path)))
    answers = engine.predict(json.load(sys.stdin), 0.60)
    rows = []
    for item in answers:
        row = dict(review=item["review"], version=item["version"])
        for i, p in enumerate(item["top3"], 1):
            row[f"category_{i}"] = p["category"]
            row[f"score_{i}"] = p["score"]
        rows.append(row)
    print(json.dumps(rows, ensure_ascii=False))
