"""Import local idempotent, depuis la racine, sans apprentissage."""

import os

os.environ.update(
    MLFLOW_DISABLE_TELEMETRY="true",
    MLFLOW_DISABLE_AGENT_HINT="1",
    DO_NOT_TRACK="1",
    MLFLOW_ENABLE_ARTIFACTS_PROGRESS_BAR="false",
)
import csv, fcntl, sys, shutil, tempfile, time, json
from datetime import datetime, timezone
from pathlib import Path
import mlflow
from mlflow import MlflowClient
from mlflow.entities import Metric, Param
from mlflow.models import ModelSignature
from mlflow.types import Schema, ColSpec
from mlflow.exceptions import MlflowException
import pandas as pd
from manifest import verify, sha
from ops_runs import APPROVED, EXPS, NAME, digest, plans, read, serialized

URI = "http://127.0.0.1:5001"
mlflow.set_tracking_uri(URI)
mlflow.set_registry_uri(URI)
client = MlflowClient(tracking_uri=URI, registry_uri=URI)
EXPORT = Path(".ops/mlflow_runs.csv")


def experiment(group):
    return f"ReclaML_{group:02d}_{EXPS[group][0]}"


def consistency(run, p):
    if (
        run.info.status != "FINISHED"
        or run.data.params != p["params"]
        or run.data.metrics != p["metrics"]
        or any(run.data.tags.get(k) != v for k, v in p["tags"].items())
        or run.info.run_name != p["name"]
    ):
        raise ValueError("Import divergent " + run.info.run_id)


def catalog(write=False):
    verify()
    entries = []
    for group, (_, description) in EXPS.items():
        exp = client.get_experiment_by_name(experiment(group))
        if not exp and write:
            exp = client.get_experiment(
                client.create_experiment(
                    experiment(group), tags={"mlflow.note.content": description}
                )
            )
        if (
            not exp
            or not exp.artifact_location.startswith("mlflow-artifacts:/")
            or exp.lifecycle_stage != "active"
        ):
            raise RuntimeError(f"Expérience locale indisponible {group}")
        matched = {}
        for run in client.search_runs([exp.experiment_id], max_results=10000):
            identity = run.data.tags.get("import_id")
            if identity:
                if identity in matched:
                    raise ValueError("Doublon " + identity)
                matched[identity] = run
        for p in plans():
            if p["group"] != group:
                continue
            key = digest(p)
            run = matched.get(key)
            if run is None:
                if not write:
                    raise ValueError("Import manquant " + p["name"])
                run = client.create_run(
                    exp.experiment_id,
                    run_name=p["name"],
                    tags={
                        **p["tags"],
                        "import_id": key,
                        "imported_at": datetime.now(timezone.utc).isoformat(),
                        "mlflow.note.content": description
                        + " "
                        + p["tags"]["origin"]
                        + " • "
                        + p["tags"]["source_file"],
                    },
                )
                rid = run.info.run_id
                now = int(time.time() * 1000)
                client.log_batch(
                    rid,
                    metrics=[Metric(k, v, now, 0) for k, v in p["metrics"].items()],
                    params=[Param(k, v) for k, v in p["params"].items()],
                )
                client.log_dict(rid, p["data"], "evaluation.json")
                for f in p["files"]:
                    client.log_artifact(
                        rid, f, "figures" if f.endswith(".png") else "references"
                    )
                client.set_terminated(rid)
                run = client.get_run(rid)
                created = True
            else:
                created = False
            consistency(run, p)
            # Le paramètre de référence identifie le code historique d’apprentissage.
            # Le paquet servi et le réajustement utilisent la révision contrôlée de phase 6.
            if p["group"] == 6 or p["name"] in APPROVED:
                key = "refit_clean_sha256" if p["group"] == 6 else "serving_clean_sha256"
                expected = sha("src/preprocess.py")
                if write and key not in run.data.tags:
                    client.set_tag(run.info.run_id, key, expected)
                    run = client.get_run(run.info.run_id)
                if run.data.tags.get(key) != expected:
                    raise ValueError("Code de nettoyage divergent " + run.info.run_id)
            entries.append((run, p, created))
    return entries


def check_files(run, p):
    with tempfile.TemporaryDirectory() as dest:
        rid = run.info.run_id

        def get(f):
            return Path(client.download_artifacts(rid, f, dest))

        if json.loads(get("evaluation.json").read_text()) != p["data"]:
            raise ValueError("Données de run incohérentes " + rid)
        for f, expected in p["files"].items():
            if (
                sha(
                    get(
                        ("figures/" if f.endswith(".png") else "references/")
                        + Path(f).name
                    )
                )
                != expected
            ):
                raise ValueError("Artefact divergent " + f)


def save_model(path, tag, weights):
    bundle = path.parent / "bundle"
    (bundle / "src").mkdir(parents=True)
    for module in ("__init__", "ml_service", "preprocess", "config"):
        shutil.copyfile(f"src/{module}.py", bundle / "src" / f"{module}.py")
    shutil.copyfile(weights, bundle / "weights.joblib")
    shutil.copyfile("scripts/registry_worker.py", bundle / "registry_worker.py")
    shutil.copyfile("requirements.txt", bundle / "requirements-api.txt")
    (bundle / "model.txt").write_text(tag)
    outputs = [ColSpec("boolean", "review"), ColSpec("string", "version")]
    for i in range(1, 4):
        outputs.extend(
            [ColSpec("string", f"category_{i}"), ColSpec("double", f"score_{i}")]
        )
    mlflow.pyfunc.save_model(
        str(path),
        python_model="scripts/registry_model.py",
        artifacts={"bundle": str(bundle)},
        signature=ModelSignature(Schema([ColSpec("string", "text")]), Schema(outputs)),
        input_example=pd.DataFrame(
            {"text": ["My mortgage lender charged my monthly payment twice."]}
        ),
        pip_requirements=[f"mlflow=={mlflow.__version__}", f"pandas=={pd.__version__}"],
        metadata={
            "runtime": "Python 3.14 / sklearn 1.9.0 via RECLAML_API_PYTHON",
            "language": "en",
        },
    )


def inspect_package(rid, tag, weights, publish=False):
    # Lire le manifeste YAML sans exécuter le code stocké dans le registre.
    import yaml

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(client.download_artifacts(rid, "model", tmp))
        bundle = folder / "artifacts/bundle"
        if (bundle / "model.txt").read_text() != tag:
            raise ValueError("Version du paquet incorrecte")
        for local, source in [
            (folder / "registry_model.py", "scripts/registry_model.py"),
            (bundle / "registry_worker.py", "scripts/registry_worker.py"),
            (bundle / "weights.joblib", weights),
            *(
                (bundle / "src" / (n + ".py"), "src/" + n + ".py")
                for n in ("__init__", "ml_service", "preprocess", "config")
            ),
        ]:
            if sha(local) != sha(source):
                raise ValueError("Paquet divergent " + source)
        spec = yaml.safe_load((folder / "MLmodel").read_text())["signature"]
        signature = {k: json.loads(spec[k]) for k in ("inputs", "outputs")}
        if publish and not any(
            a.path == "signature.json" for a in client.list_artifacts(rid)
        ):
            client.log_dict(rid, signature, "signature.json")
        if (
            json.loads(
                Path(client.download_artifacts(rid, "signature.json", tmp)).read_text()
            )
            != signature
        ):
            raise ValueError("Signature divergente")
        return signature


def register(entries):
    try:
        client.get_registered_model(NAME)
    except MlflowException as exc:
        if exc.error_code != "RESOURCE_DOES_NOT_EXIST":
            raise
        client.create_registered_model(
            NAME,
            description="ReclaML • Orientation en anglais. Les alias ne pilotent pas FastAPI. Inférence déléguée au Python 3.14 du projet.",
        )
    for name, (tag, alias, path) in APPROVED.items():
        run, p, _ = next(row for row in entries if row[1]["name"] == name)
        rid = run.info.run_id
        versions = [
            v for v in client.search_model_versions(f"name='{NAME}'") if v.run_id == rid
        ]
        if not versions:
            if not client.list_artifacts(rid, "model"):
                with tempfile.TemporaryDirectory(dir=".ops") as tmp:
                    package = Path(tmp) / "model"
                    save_model(package, tag, path)
                    client.log_artifacts(rid, str(package), "model")
            a = read("ops/classification")[tag]
            desc = (
                f"{name} · TF-IDF {a['features']} variables, n-grammes {p['params']['ngram_range']}. Anglais. "
                + ", ".join(a["classes"])
                + ". "
                + f"Test historique déjà consulté, accuracy {p['metrics']['test_accuracy']:.6f}, F1 macro {p['metrics']['test_f1_macro']:.6f}. "
                + f"Corpus {p['params']['dataset_version']} • SHA-256 {a['sha256']}. "
                + f"Import {p['tags']['source_file']} • {p['tags'].get('campaign_at', 'date initiale inconnue')}. "
                + "Scores indicatifs, classes déséquilibrées, revue sous 60 %. Utiliser le lanceur local Python 3.14."
            )
            version = client.create_model_version(
                NAME,
                f"runs:/{rid}/model",
                run_id=rid,
                description=desc,
                tags={
                    "sha256": a["sha256"],
                    "source_commit": p["tags"]["source_commit"],
                },
            )
        elif len(versions) == 1:
            version = versions[0]
        else:
            raise ValueError("Plusieurs versions pour le même run")
        inspect_package(rid, tag, path, True)
        previous = client.get_registered_model(NAME).aliases.get(alias)
        if previous is None:
            client.set_registered_model_alias(NAME, alias, version.version)
        elif str(previous) != str(version.version):
            raise ValueError("Promotion explicite requise pour " + alias)
        print(alias, version.version, rid, flush=True)


def export(entries):
    with EXPORT.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "experiment",
                "name",
                "run_id",
                "import_id",
                "source_commit",
                "kind",
                "imported_at",
                "params",
                "metrics",
            ]
        )
        for r, p, _ in entries:
            writer.writerow(
                [
                    experiment(p["group"]),
                    p["name"],
                    r.info.run_id,
                    r.data.tags["import_id"],
                    p["tags"]["source_commit"],
                    p["tags"]["kind"],
                    r.data.tags["imported_at"],
                    serialized(p["params"]),
                    serialized(p["metrics"]),
                ]
            )


def main():
    Path(".ops").mkdir(exist_ok=True)
    with open(".ops/import.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        entries = catalog(True)
        print(
            "Total",
            len(entries),
            "Créations",
            sum(row[2] for row in entries),
            flush=True,
        )
        for run, p, _ in entries:
            check_files(run, p)
        register(entries)
        export(entries)


if __name__ == "__main__":
    main()
