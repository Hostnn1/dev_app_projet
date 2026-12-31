"""Modèle MLflow construit depuis le code. Aucun joblib chargé dans Python 3.11."""

from pathlib import Path
import os, json, subprocess
import pandas as pd
import mlflow


class ReclaML(mlflow.pyfunc.PythonModel):
    def predict(self, context, model_input):
        folder = Path(context.artifacts["bundle"])
        tag = (folder / "model.txt").read_text()
        python = Path(
            os.getenv("RECLAML_API_PYTHON", ".venv-api/bin/python")
        ).absolute()
        result = subprocess.run(
            [
                str(python),
                "-I",
                str(folder / "registry_worker.py"),
                tag,
                str(folder / "weights.joblib"),
            ],
            input=json.dumps(model_input["text"].tolist()),
            capture_output=True,
            text=True,
            timeout=90,
            env={"PATH": "/usr/bin:/bin", "LC_CTYPE": "UTF-8"},
        )
        if result.returncode:
            raise ValueError(
                "Vérifier l’environnement API, l’intégrité et la validité des textes."
            )
        return pd.DataFrame(json.loads(result.stdout))


mlflow.models.set_model(ReclaML())
