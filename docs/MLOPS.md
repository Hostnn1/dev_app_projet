# Reproduire les contrôles de ReclaML

## Consulter les mesures sans données privées

La [table CSV](../reports/mlflow_runs.csv) contient 52 expériences importées depuis les phases antérieures et une reproduction réelle enregistrée en phase 7, soit 53 exécutions dans six expériences. Ces identifiants et commits concernent l’historique de recherche séparé. Le script suivant recalcule leurs identités depuis les résultats figés, compare paramètres et métriques puis vérifie les ressources du manifeste livrées, sans Python scientifique ni nouvel entraînement.

```sh
python3 scripts/audit_catalog.py
```

Utiliser Python 3.11 ou plus récent. Pour bénéficier de l’interface, préparer l’image selon le [guide rapide](../DEMARRAGE_RAPIDE.md) puis exécuter les commandes suivantes.

```sh
docker compose --profile ops up -d
docker compose --profile ops logs --tail 1 import-metrics
```

À la fin de l’import, ouvrir [Experiments](http://127.0.0.1:5002/#/experiments). Chaque copie possède un identifiant local et conserve une référence à l’original. Un deuxième import compare les mesures et n’ajoute aucune copie identique. L’import inclut les paramètres et métriques, sans modèles PyFunc. L’export Docker reste séparé du [registre historique](../reports/phase7_verification.json). Les figures et matrices se consultent dans [reports](../reports/).

## Reconstituer le suivi natif

Réservé à un clone de recherche disposant des **26 fichiers DVC autorisés**. Les commandes shell ont été conçues pour macOS ou un environnement POSIX. Python 3.14 et scikit-learn 1.9.0 chargent les modèles. MLflow 3.19.0 et DVC 3.68.0 utilisent Python 3.11. Le verrou ops provient de macOS ARM64. Ne pas charger les binaires dans un environnement scientifique divergent.

```bash
python3.14 -m venv .venv-api
.venv-api/bin/python -m pip install -r requirements-phase7-checks.txt
bash scripts/install_ops.sh
```

Suivre la [restauration DVC](DVC.md) puis, dans un premier terminal, lancer `bash scripts/start_mlflow.sh`. Dans un autre terminal, importer et vérifier le registre local.

```bash
.venv-ops/bin/python scripts/manifest.py
.venv-ops/bin/python scripts/track.py
.venv-ops/bin/python scripts/verify_mlops.py
.venv-ops/bin/python -m unittest tests.ops_phase7 -v
```

Le [registre natif](MLFLOW.md) associe la version 1 au SGD, alias `baseline`, et la version 2 au modèle optimisé, alias `champion`, dans l’instance historique. Les numéros sont attribués par instance. L’API charge ses propres fichiers contrôlés. Les contrôles n’autorisent pas de promotion automatique.

## Notebooks et expériences

Ouvrir les [quatre notebooks](../notebooks/) enregistrés sur GitHub ou via `.venv-api/bin/jupyter lab notebooks`. Les sorties sont incluses. Pour les recalculer, travailler dans une copie de recherche. Le premier notebook demande le ZIP, le deuxième le ZIP et les expériences de phase 3, le troisième s’appuie sur les documents et traces de génération, le quatrième demande aussi les outils ops et le stockage préparé. La consultation du CSV ne demande aucun de ces services.

`python3 scripts/verify_phase6.py` contrôle les traces documentaires avec les dépendances d’application. Les tests réels `python3 -m unittest tests.integration_rag -v` exigent un Ollama natif préparé. Les scripts de campagne sont décrits dans les [résultats ML](../reports/phase3_ml.md) et le [guide RAG](RAG.md). Les exécuter uniquement dans une copie distincte avec les données et les autorisations requises. `dvc repro` vérifie les références. L’ajustement volontaire du modèle sélectionné est une opération différente décrite [ici](DVC.md).
