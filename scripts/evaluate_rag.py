"""Sélection sur validation, puis mesure unique hors réglage, avec journal des questions synthétiques."""

import argparse
import csv
import importlib.metadata as packages
import json
import sys
from dataclasses import asdict, replace
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from statistics import mean
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config import RagConfig
from src.rag import answer
from src.rag_index import inventory, local, tag
from src.retrieval import DOCS, rank

REPORT = ROOT / "reports"
LOCK = REPORT / "phase6_selection.json"
METHODS = ["lexical", "semantic", "hybrid"]


def save(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )


def fingerprints(cfg):
    models = inventory(cfg)
    return {
        "files": {
            f: sha256((ROOT / f).read_bytes()).hexdigest()
            for f in (
                "knowledge/FAQ.md",
                "knowledge/CGV.md",
                "evaluation/validation.json",
                "evaluation/test.json",
                "src/config.py",
                "src/rag_index.py",
                "src/retrieval.py",
                "src/rag.py",
            )
        },
        "models": {tag(n): models[tag(n)]["digest"] for n in (cfg.llm, cfg.encoder)},
        "ollama": local(cfg, "version")["version"],
        "versions": {
            k: packages.version(k) for k in ("numpy", "scikit-learn", "httpx")
        },
    }


def read(split):
    items = json.loads((ROOT / "evaluation" / (split + ".json")).read_text())
    sections = {d["section"] for d in DOCS}
    assert (
        len(items)
        == len({d["id"] for d in items})
        == len({d["question"] for d in items})
    )
    assert all(
        d["expected"]
        and set(d["sources"]) <= sections
        and bool(d["sources"]) != d["abstain"]
        for d in items
    )
    return items


def experiment(items, cfg, method):
    # Échauffement hors chronométrage. Aucun repli silencieux dans la comparaison.
    rank("Comment déposer une réclamation ?", cfg, method, strict=True)
    results = []
    for item in items:
        start = perf_counter()
        r = rank(item["question"], cfg, method, strict=True)
        elapsed = (perf_counter() - start) * 1000
        truth = set(item["sources"])
        row = dict(
            id=item["id"],
            type=item["type"],
            truth=item["sources"],
            top3=r.refs[:3],
            score=min(r.scores),
            allowed=r.allowed,
            proposed=[h["section"] for h in r.selected],
            ms=elapsed,
        )
        if truth:
            row.update(
                {
                    f"hit{k}": int(bool(truth.intersection(r.refs[:k])))
                    for k in (1, 2, 3)
                }
            )
            row.update(
                recall3=len(truth.intersection(r.refs[:3])) / len(truth),
                rr=1 / (min(r.refs.index(ref) for ref in truth) + 1),
            )
        results.append(row)
    return results


def metrics(rows, threshold):
    positives = [r for r in rows if r["truth"]]
    negatives = [r for r in rows if not r["truth"]]
    for r in rows:
        r["returned"] = (
            r["proposed"] if r["allowed"] and r["score"] >= threshold else []
        )
    exact = mean(set(r["returned"]) == set(r["truth"]) for r in positives)
    correct = mean(not r["returned"] for r in negatives)
    return {
        **{
            k: mean(r[k] for r in positives)
            for k in ("hit1", "hit2", "hit3", "recall3", "rr")
        },
        "n_pos": len(positives),
        "n_neg": len(negatives),
        "abstention": correct,
        "unjustified": 1 - correct,
        "exact": exact,
        "objective": (exact + correct) / 2,
        "search_ms": mean(r["ms"] for r in rows),
        "threshold": threshold,
    }


def tune():
    cfg = RagConfig()
    records = {}
    for method in METHODS:
        rows = experiment(read("validation"), cfg, method)
        grid = [metrics(rows, i / 100) for i in range(5, 86, 5)]
        winners = [
            r for r in grid if r["objective"] == max(x["objective"] for x in grid)
        ]
        t = winners[-1]["threshold"]
        records[method] = dict(grid=grid, metrics=metrics(rows, t), rows=rows)
        print(method, records[method]["metrics"])
    winner = max(
        METHODS,
        key=lambda k: tuple(
            records[k]["metrics"][m] for m in ("objective", "recall3", "rr")
        ),
    )
    cfg = replace(
        cfg,
        enabled=True,
        method=winner,
        **{k: records[k]["metrics"]["threshold"] for k in METHODS},
    )
    return dict(
        at=datetime.now(timezone.utc).isoformat(),
        config=asdict(cfg),
        fingerprints=fingerprints(cfg),
        validation=records,
    )


def evaluate(lock):
    cfg = RagConfig(**lock["config"])
    if lock["fingerprints"] != fingerprints(cfg):
        raise ValueError("Empreintes différentes de la sélection")
    items = read("test")
    assert not {i["question"] for i in items} & {
        i["question"] for i in read("validation")
    }
    runs = {}
    for method in METHODS:
        rows = experiment(items, cfg, method)
        runs[method] = dict(metrics=metrics(rows, getattr(cfg, method)), rows=rows)
        print(method, runs[method]["metrics"], flush=True)
    ledger = []
    for item in items:
        start = perf_counter()
        response = answer(item["question"], cfg)
        total = (perf_counter() - start) * 1000
        if response["method"] != cfg.method:
            raise RuntimeError("Incident embeddings pendant la mesure")
        refs = [s["section"] for s in response["sources"]]
        valid = sum(
            int(
                d in DOCS
                and d["excerpt"] in (ROOT / "knowledge" / d["document"]).read_text()
            )
            for d in response["sources"]
        )
        ledger.append(
            dict(
                id=item["id"],
                mode=response["mode"],
                text=response["answer"],
                refs=refs,
                valid_citations=valid,
                exact_sources=set(refs) == set(item["sources"]),
                total_ms=total,
                search_ms=response["search_ms"],
                generation_ms=response["generation_ms"],
            )
        )
    attempts = [r for r in ledger if r["generation_ms"] is not None]
    negatives = [r for r, i in zip(ledger, items) if i["abstain"]]
    positive = [r for r, i in zip(ledger, items) if not i["abstain"]]
    summary = dict(
        modes={
            m: sum(r["mode"] == m for r in ledger)
            for m in ("rag", "extrait", "abstention")
        },
        attempts=len(attempts),
        generation_ms=mean(r["generation_ms"] for r in attempts) if attempts else None,
        search_ms=mean(r["search_ms"] for r in ledger),
        total_ms=mean(r["total_ms"] for r in ledger),
        citations=sum(len(r["refs"]) for r in ledger),
        valid=sum(r["valid_citations"] for r in ledger),
        unjustified=sum(r["mode"] != "abstention" for r in negatives),
        positive_exact=sum(r["exact_sources"] for r in positive),
        missed=sum(r["mode"] == "abstention" for r in positive),
    )
    print(summary)
    return dict(
        at=datetime.now(timezone.utc).isoformat(),
        selection_sha256=sha256(LOCK.read_bytes()).hexdigest(),
        config=lock["config"],
        fingerprints=lock["fingerprints"],
        test=runs,
        answers=ledger,
        summary=summary,
    )


def export(lock, results, folder):
    save(folder / "phase6_results.json", results)
    with (folder / "rag_comparison.csv").open("w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=["split", "method", *results["test"]["lexical"]["metrics"]],
            lineterminator="\n",
        )
        writer.writeheader()
        for split, data in (("validation", lock), ("test", results)):
            for k in METHODS:
                writer.writerow(
                    dict(split=split, method=k, **data[split][k]["metrics"])
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["validate", "test"])
    parser.add_argument("--output", type=Path, default=REPORT)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    if args.stage == "validate":
        path = args.output / LOCK.name
        if path.exists():
            sys.exit(
                "Sélection déjà enregistrée. Utiliser --output dans un autre dossier."
            )
        save(path, tune())
    else:
        if (args.output / "phase6_results.json").exists():
            sys.exit("Évaluation déjà enregistrée. Choisir un dossier de reproduction.")
        frozen = json.loads(LOCK.read_text())
        export(frozen, evaluate(frozen), args.output)
