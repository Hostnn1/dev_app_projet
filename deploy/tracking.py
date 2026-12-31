"""Copie contrôlée des paramètres et métriques dans le seul serveur du profil ops."""

import csv, json, sys, time
from mlflow import MlflowClient
from mlflow.entities import Metric, Param

uri = "http://127.0.0.1:5000"
client = MlflowClient(tracking_uri=uri, registry_uri=uri)
rows = list(csv.DictReader(sys.stdin))
if len(rows) != 53 or len({r["import_id"] for r in rows}) != 53:
    raise ValueError("Catalogue de phase 7 inattendu")
created = 0
for row in rows:
    name = row["experiment"]
    exp = client.get_experiment_by_name(name)
    eid = (
        exp.experiment_id
        if exp
        else client.create_experiment(
            name,
            tags={
                "mlflow.note.content": "Copie Docker des mesures ReclaML. Registre natif et artefacts séparés."
            },
        )
    )
    iid = row["import_id"]
    params = json.loads(row["params"])
    metrics = json.loads(row["metrics"])
    runs = [r for r in client.search_runs([eid]) if r.data.tags.get("source_id") == iid]
    if not runs:
        rid = client.create_run(
            eid,
            run_name=row["name"],
            tags={
                "source_id": iid,
                "native_run": row["run_id"],
                "origin": "Copie locale phase 7",
                "kind": row["kind"],
                "source_commit": row["source_commit"],
            },
        ).info.run_id
        client.log_batch(
            rid,
            metrics=[
                Metric(k, v, int(time.time() * 1000), 0) for k, v in metrics.items()
            ],
            params=[Param(k, v) for k, v in params.items()],
        )
        client.set_terminated(rid)
        runs = [client.get_run(rid)]
        created += 1
    if (
        len(runs) != 1
        or runs[0].data.metrics != metrics
        or runs[0].data.params != params
        or runs[0].info.status != "FINISHED"
    ):
        sys.exit("Divergence dans le suivi Docker")
print("53 copies vérifiées, créations", created)
