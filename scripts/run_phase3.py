"""Orchestration locale, avec verrou entre choix et test. Exécuter depuis la racine."""
import argparse
import csv
import json
import os
import shutil
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import joblib
import numpy as np
from threadpoolctl import threadpool_limits
from scripts.phase3_ml import (DIR, HISTORY, LABELS, REFERENCE, baseline, calibration,
                               check_reference, load_data, metrics, sha, timestamp, write)
from scripts.phase3_search import optimize
from src.preprocess import clean

RESULT = Path("reports/phase3_results.json")
CSV = Path("reports/model_comparison.csv")
LOCK = Path("reports/phase3_selection.json")
ARTIFACT = DIR/"candidate.joblib"

# Liste fermée de noms communs métier. Aucun extrait ni nom propre du corpus.
SAFE_TERMS = set("""
loan loans vehicle dealer auto car contract finance financing leasing lease repossession
payday personal title lender installment truck automobile
card cards purchase purchases merchant charge charges debit prepaid dispute fraud
limit reward rewards credit balance interest refund statement transaction
bank banking account accounts checking savings deposit deposits withdrawal overdraft
check funds cash atm branch closed money fees fee payment payments
report reporting bureau bureaus reports score scores file inquiry inquiries
information identity incorrect items investigation removal remove bankruptcy
mortgage mortgages foreclosure escrow home property refinance modification house
insurance servicing lender servicer principal sale application rate short
student education school college tuition federal private repayment deferment
university forbearance enrollment income aid students consolidation
debt debts collection collector collectors agency calling calls harassment medical
owe owed validation phone bill contact letter collect paid hospital
transfer transfers wire sent send recipient currency remittance international
electronic virtual received sender exchange transaction bitcoin wallet service
""".split())

# Deux versions d'une même situation fictive pour chacune des huit classes.
FICTIONS = [
    ("My auto loan was rejected.", "The car dealer submitted my financing application twice and the vehicle lender refused to correct the installment contract."),
    ("My credit card was charged twice.", "I used my credit card for a single purchase and the merchant charged the same amount twice on my monthly card statement."),
    ("My checking account is locked.", "The bank froze the balance of my checking account after a deposit and the branch cannot explain why my debit access is suspended."),
    ("My credit report is wrong.", "I requested a correction because the credit bureau listed an inquiry on my credit report for an account I never opened."),
    ("My mortgage escrow is incorrect.", "The mortgage servicer increased the escrow on my home loan after counting the same property insurance premium twice."),
    ("My student loan balance is wrong.", "The student loan servicer ignored my tuition repayment while I was enrolled at college and refused to review the education loan balance."),
    ("A debt collector keeps calling.", "A collection agency calls about a medical debt that I do not owe and the collector has ignored my written request for verification."),
    ("My wire transfer never arrived.", "I sent an international money transfer but the intended recipient never received the funds and the wire transfer service refused a refund.")
]


def predict_three(vec, model, text):
    row = vec.transform([clean(text)])
    if row.nnz < 2:
        raise ValueError("Texte insuffisant")
    p = model.predict_proba(row)[0]
    assert np.isclose(p.sum(), 1.) and np.all((p >= 0) & (p <= 1))
    return [(str(model.classes_[i]), float(p[i])) for i in p.argsort()[::-1][:3]]


def examples(vec, model):
    out = []
    for expected, (short, detail) in zip(LABELS, FICTIONS, strict=True):
        long = (short + " " + detail + " I contacted support three times over the past month. "
                "Each time I was asked to provide the same documents. I have already sent them "
                "and would like a written explanation of the error and a clear date for resolution.")
        for kind, text in (("court", short), ("long", long)):
            out.append(dict(expected=expected, kind=kind, fiction=text, characters=len(text),
                            top3=predict_three(vec, model, text)))
    return out


def terms(vec, model):
    # Pour un SVC calibré, interpréter la marge du SVC sous-jacent uniquement.
    linear = model.calibrated_classifiers_[0].estimator if hasattr(model, "calibrated_classifiers_") else model
    if not hasattr(linear, "coef_"):
        return {}
    names = vec.get_feature_names_out()
    return {str(label): [(str(names[i]), float(row[i])) for i in row.argsort()[::-1]
                         if row[i] > 0 and names[i] in SAFE_TERMS][:5]
            for label, row in zip(linear.classes_, linear.coef_, strict=True)}


def comparison(data):
    summary = ["accuracy", "balanced_accuracy", "precision_macro", "recall_macro",
               "f1_macro", "f1_weighted"]
    rows = []
    for run in data["runs"]:
        scores = run["validation"]
        row = dict(id=run["id"], family=run["family"], split="validation",
                   **{k: scores[k] for k in summary}, fit_s=run["fit_s"],
                   inference_ms=run["inference_ms"], tfidf_fit_s=run["tfidf"]["fit_s"],
                   tfidf_transform_s=run["tfidf"]["transform_s"], features=run["tfidf"]["features"],
                   **run["artifact"], ece=scores.get("calibration", {}).get("ece"),
                   params=json.dumps(run["params"], ensure_ascii=False),
                   vectorizer=json.dumps(run["vectorizer"], ensure_ascii=False))
        for k in LABELS:
            row.update({k+"_"+key: val for key, val in scores["report"][k].items()})
        rows.append(row)
    with CSV.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def seal():
    lock = json.loads((DIR/"selection.json").read_text())
    if LOCK.exists():
        assert lock == json.loads(LOCK.read_text())
    else:
        write(LOCK, lock)
    assert lock["validated_sha256"] == sha(DIR/"validated.json")
    data = json.loads((DIR/"validated.json").read_text())
    assert all(lock[k] == v for k, v in data["selection"].items())
    row = next(r for r in data["runs"] if r["id"] == lock["candidate"])
    source = Path(row["artifact"]["path"])
    assert sha(source) == lock["sha256"]
    if not ARTIFACT.exists():
        shutil.copyfile(source, ARTIFACT)
    assert sha(ARTIFACT) == lock["sha256"]
    return data


def final():
    if RESULT.exists():
        raise RuntimeError("Évaluation déjà enregistrée")
    start = perf_counter()
    data = seal()
    v, m = joblib.load(ARTIFACT)
    data["fiction"] = examples(v, m)
    data["terms"] = terms(v, m)
    parts, audit = load_data()
    assert data["audit"]["partitions"] == audit["partitions"]
    x, y = parts["test"]
    del parts
    entry = dict(artifact=str(ARTIFACT), evaluated_at=timestamp(), lock_sha256=sha(LOCK))
    print("Évaluation du candidat figé", data["selection"]["candidate"], flush=True)
    with threadpool_limits(limits=1):
        t = perf_counter()
        matrix = v.transform(x)
        entry["transform_s"] = perf_counter()-t
        t = perf_counter()
        proba = m.predict_proba(matrix)
        entry["predict_proba_s"] = perf_counter()-t
        entry.update(metrics(y, m.classes_[proba.argmax(axis=1)]))
        entry["calibration"] = calibration(y, proba)
    entry["historical_test_previously_used"] = True
    data["test"] = entry
    data["historical_test"] = json.loads(HISTORY.read_text())["scores"]
    data["final_s"] = perf_counter()-start
    data["finished"] = timestamp()
    write(RESULT, data)
    comparison(data)
    verify()


def verify():
    check_reference()
    data = json.loads(RESULT.read_text())
    assert sha(LOCK) == data["test"]["lock_sha256"]
    decision = json.loads(LOCK.read_text())
    assert all(decision[k] == v for k, v in data["selection"].items())
    validated = DIR/"validated.json"
    assert sha(validated) == decision["validated_sha256"]
    assert all(data[k] == v for k, v in json.loads(validated.read_text()).items())
    assert data["selection"]["frozen_at"] < data["test"]["evaluated_at"]
    assert len(data["cv"]) == len(data["fold_sha256"]) == 3
    for cv in data["cv"]:
        profiles = cv["profiles"]
        assert len(profiles) == 5 and cv["best"] == np.argmax([p["mean"] for p in profiles])
        for profile in profiles:
            scores = profile["folds"]
            assert len(scores) == 3 and np.isfinite(scores).all()
            assert np.isclose(np.mean(scores), profile["mean"])
            assert np.isclose(np.std(scores), profile["std"])
    with CSV.open(encoding="utf-8") as f:
        rows = {row["id"]: row for row in csv.DictReader(f)}
    assert len(rows) == len(data["runs"]) == 16
    for run in data["runs"]:
        assert sha(Path(run["artifact"]["path"])) == run["artifact"]["sha256"]
        row = rows[run["id"]]
        assert row["sha256"] == run["artifact"]["sha256"] and row["split"] == "validation"
        for key in ("accuracy", "balanced_accuracy", "precision_macro", "recall_macro",
                    "f1_macro", "f1_weighted"):
            assert np.isclose(float(row[key]), run["validation"][key])
    assert sha(ARTIFACT) == decision["sha256"]
    vec, model = joblib.load(ARTIFACT)
    assert list(model.classes_) == LABELS and vec.idf_.size == model.n_features_in_
    for example in data["fiction"]:
        pred = predict_three(vec, model, example["fiction"])
        assert [p[0] for p in pred] == [p[0] for p in example["top3"]]
        assert np.allclose([p[1] for p in pred], [p[1] for p in example["top3"]])
    for metrics_row in [data["test"]] + [r["validation"] for r in data["runs"]]:
        cm = np.array(metrics_row["matrix"])
        assert cm.sum() == 18000 and cm.shape == (8, 8)
        assert np.isclose(cm.trace()/cm.sum(), metrics_row["accuracy"])
        assert np.isclose((2*cm.diagonal()/(cm.sum(0)+cm.sum(1))).mean(), metrics_row["f1_macro"])
        assert np.allclose(cm/cm.sum(1)[:, None], metrics_row["normalized"])
    print("Empreintes, décision, matrices et métriques vérifiées.")


def main():
    os.chdir(ROOT)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["baseline", "search", "seal", "final", "verify", "all"],
                        nargs="?", default="verify")
    stage = parser.parse_args().stage
    if stage in ("baseline", "search", "all") and (LOCK.exists() or RESULT.exists()):
        raise SystemExit("Campagne figée. Utiliser verify ou une copie de travail vierge.")
    if stage in ("baseline", "all") and not (DIR/"baseline.json").exists():
        baseline()
    if stage in ("search", "all") and not (DIR/"selection.json").exists():
        optimize()
    if stage in ("seal", "all"):
        seal()
    if stage in ("final", "all"):
        final()
    if stage == "verify":
        verify()


if __name__ == "__main__":
    main()
