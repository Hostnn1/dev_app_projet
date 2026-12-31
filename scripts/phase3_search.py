"""Sélection sur validation et calibration interne. Aucun accès aux exemples de test."""
import json
import warnings
from time import perf_counter

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from scripts.phase3_ml import (BASE, DIR, FAMILIES, LABELS, MINOR, REFERENCE, SEED,
                               digest_pairs, estimator, load_data, record, sha,
                               timestamp, train_one, vectorize, write)


def folds():
    return StratifiedKFold(n_splits=3, shuffle=True, random_state=SEED)


def pipeline(family):
    return Pipeline([("tfidf", TfidfVectorizer(**BASE)), ("clf", estimator(family))])


def grid(family):
    # Profils couplés pour borner le coût. Pas de produit cartésien implicite.
    rows = []
    for i, (order, cap, freq, sublinear, weight) in enumerate([
        (1, 45000, 4, True, None),
        (1, 45000, 4, True, "balanced"),
        (1, 12000, 6, False, None),
        (2, 45000, 4, True, None),
        (2, 90000, 3, True, None),
    ]):
        values = dict(tfidf__ngram_range=(1, order), tfidf__max_features=cap,
                      tfidf__min_df=freq, tfidf__sublinear_tf=sublinear)
        if family in FAMILIES[3:]:
            values["clf__class_weight"] = weight
        if family == "SGD":
            values.update(clf__alpha=[1e-5, 1e-5, 2e-5, 5e-6, 5e-6][i],
                          clf__penalty="elasticnet" if i == 2 else "l2")
        elif family in ("LogisticRegression", "LinearSVC"):
            values["clf__C"] = [1., 1., .5, 1., 2.][i]
            if family == "LinearSVC" and i == 2:
                values.update(clf__penalty="l1", clf__dual=False)
        else:
            values["clf__alpha"] = [.1, .01, 1., .1, .05][i]
        rows.append({k: [v] for k, v in values.items()})
    return rows


def score(r):
    return r["validation"]["f1_macro"]


def candidates(runs):
    # Une famille par place, sur le TF-IDF commun, y compris la variante équilibrée.
    best = []
    for f in FAMILIES[1:]:
        best.append(max((r for r in runs if r["id"] in (f, f+"-balanced")), key=score))
    return sorted(best, key=score, reverse=True)[:3]


def search(family, train, validation, workers=3):
    x, y = train
    xv, yv = validation
    cv = GridSearchCV(pipeline(family), grid(family), scoring="f1_macro", cv=folds(),
                      refit=False, error_score="raise", n_jobs=workers, pre_dispatch=workers)
    print("Début CV", family, flush=True)
    start = perf_counter()
    with joblib.parallel_config(backend="loky", inner_max_num_threads=1,
                                temp_folder=str(DIR.resolve()), max_nbytes=None):
        cv.fit(x, y)
    elapsed = perf_counter()-start
    out = cv.cv_results_
    profiles = [dict(params=p, mean=out["mean_test_score"][i], std=out["std_test_score"][i],
                     folds=[out[f"split{j}_test_score"][i] for j in range(3)],
                     fit_s=out["mean_fit_time"][i], rank=int(out["rank_test_score"][i]))
                for i, p in enumerate(out["params"])]
    winner = pipeline(family).set_params(**cv.best_params_)
    v = winner["tfidf"]
    vec, a, b, timing = vectorize(x, xv, v.get_params())
    row = train_one(family+"-CV", family, winner["clf"], vec, a, b, y, yv, timing)
    return dict(family=family, elapsed_s=elapsed, profiles=profiles,
                best=int(cv.best_index_), workers=workers), row


def calibrate(source, train, validation):
    """Sigmoïdes sur marges hors pli, puis un seul modèle ajusté sur tout train."""
    x, y = train
    xv, yv = validation
    path = DIR / (source["id"]+".joblib")
    assert sha(path) == source["artifact"]["sha256"]
    vec, svc = joblib.load(path)
    pipe = Pipeline([("tfidf", vec), ("clf", svc)])
    model = CalibratedClassifierCV(pipe, method="sigmoid", cv=folds(), ensemble=False, n_jobs=1)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        start = perf_counter()
        model.fit(x, y)
        fit_s = perf_counter() - start
    expected = model.predict_proba(xv)
    # Extraire le TF-IDF du pipeline final pour le format (vectoriseur, classifieur)
    # de ReclaML. Cette adaptation dépend de sklearn 1.9.0 et est testée sur tout val.
    fitted = model.calibrated_classifiers_[0]
    vec, clf = fitted.estimator.steps[0][1], fitted.estimator.steps[1][1]
    fitted.estimator = clf
    model.estimator = svc
    model.n_features_in_ = clf.n_features_in_
    start = perf_counter()
    b = vec.transform(xv)
    timing = dict(source["tfidf"], transform_s=perf_counter()-start, fit_s=None)
    assert np.allclose(model.predict_proba(b), expected, atol=1e-12, rtol=0)
    params = dict(base=source["id"], method="sigmoid", cv=3, ensemble=False,
                  source_params=source["params"])
    return record("LinearSVC-cal", "LinearSVC", vec, model, b, yv, timing, fit_s,
                  sorted({w.category.__name__ for w in caught}), params)


def minority(row):
    return float(np.mean([row["validation"]["report"][k]["f1-score"] for k in MINOR]))


def paired_interval(y, p, q, draws=2000):
    """Bootstrap apparié sur le triplet (vérité, prédiction candidate, référence)."""
    indices = {label: i for i, label in enumerate(LABELS)}
    a, b, c = (np.array([indices[t] for t in values]) for values in (y, p, q))
    k = len(indices)
    counts = np.bincount((a*k+b)*k+c, minlength=k**3)
    simu = np.random.default_rng(SEED).multinomial(len(y), counts/len(y), size=draws)
    cubes = simu.reshape(draws, k, k, k)

    def macro(m):
        denominators = m.sum(1)+m.sum(2)
        return (2*np.diagonal(m, axis1=1, axis2=2)/np.maximum(1, denominators)).mean(1)
    delta = macro(cubes.sum(3))-macro(cubes.sum(2))
    return np.quantile(delta, [.025, .975]).tolist()


def choose(runs, validation):
    # Les marges SVC sans calibration ne sont pas des probabilités.
    pool = [r for r in runs if "calibration" in r["validation"] and not r["warnings"]]
    reference = next(r for r in pool if r["id"] == "SGD")
    best = max(pool, key=lambda r: (score(r), minority(r), -r["artifact"]["bytes"],
                                    -r["inference_ms"]))
    xv, yv = validation
    path = DIR / (best["id"]+".joblib")
    assert sha(path) == best["artifact"]["sha256"]
    v, m = joblib.load(path)
    v0, m0 = joblib.load(REFERENCE)
    ci = paired_interval(yv, m.predict(v.transform(xv)), m0.predict(v0.transform(xv)))
    gain = score(best)-score(reference)
    diff = minority(best)-minority(reference)
    recommend = gain >= .002 and ci[0] > 0 and diff >= -.005
    return dict(candidate=best["id"], validation_gain=gain, minority_gain=diff,
                ci95=ci, bootstrap_draws=2000, recommend_change=recommend,
                decision="candidate" if recommend else "reference",
                rule=dict(min_gain=.002, min_ci_exclusive=0, min_minority_gain=-.005),
                frozen_at=timestamp(), sha256=best["artifact"]["sha256"])


def optimize(workers=3):
    if (DIR/"selection.json").exists():
        raise RuntimeError("Décision figée, recherche désactivée")
    start = perf_counter()
    data = json.loads((DIR/"baseline.json").read_text())
    parts, audit = load_data()
    assert audit["partitions"] == data["audit"]["partitions"]
    tr, va = parts["train"], parts["validation"]
    del parts
    data["cv"] = []
    data["fold_sha256"] = [
        {name: digest_pairs([tr[0][i] for i in ids], [tr[1][i] for i in ids])
         for name, ids in (("fit", fit), ("holdout", valid))}
        for fit, valid in folds().split(*tr)]
    with threadpool_limits(limits=1):
        for r in candidates(data["runs"]):
            f = r["family"]
            progress = DIR / (f+"-search.json")
            if progress.exists():
                saved = json.loads(progress.read_text())
                assert saved["folds"] == data["fold_sha256"] and saved["grid"] == json.loads(json.dumps(grid(f)))
                cv, row = saved["cv"], saved["run"]
                assert sha(Path(row["artifact"]["path"])) == row["artifact"]["sha256"]
            else:
                cv, row = search(f, tr, va, workers)
                write(progress, dict(folds=data["fold_sha256"], grid=grid(f), cv=cv, run=row))
            cv["before"] = r["id"]
            data["cv"].append(cv)
            data["runs"].append(row)
        source = max((r for r in data["runs"] if r["family"] == "LinearSVC"), key=score)
        data["runs"].append(calibrate(source, tr, va))
        decision = choose(data["runs"], va)
    data["optimization_s"] = perf_counter()-start
    data["selection"] = decision
    write(DIR/"validated.json", data)
    decision_file = dict(decision, validated_sha256=sha(DIR/"validated.json"))
    write(DIR/"selection.json", decision_file)
    print("Décision figée", decision, flush=True)
