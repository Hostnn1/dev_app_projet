# MLflow · Suivi et Model Registry

Le [profil ops](DOCKER.md) suffit pour consulter les mesures sur 5002. La procédure ci-dessous concerne la plateforme de recherche originale. Les imports natifs exigent le corpus et tous les artefacts du manifeste, au-delà des deux modèles distribués. Les références de commits du catalogue renvoient au dépôt de développement conservé séparément.

## Démarrer et consulter

Lancer `bash scripts/start_mlflow.sh`, puis ouvrir [Experiments](http://127.0.0.1:5001/#/experiments). Choisir **Model training** si le mode GenAI est affiché. Le nouvel export natif reste dans `.ops/mlflow_runs.csv`, séparé du [catalogue livré](../reports/mlflow_runs.csv). Le lanceur vérifie le port 5001, limite la liaison à 127.0.0.1, désactive la télémétrie et utilise un processus avec SQLite dans `.ops/tracking.db` et les artefacts sous `.ops/artifacts/`. Arrêter par Ctrl+C. La base et les fichiers privés doivent être conservés ensemble. Une copie de la base seule ne suffit pas pour recharger les modèles.

| Groupe | Unité de mesure | Runs |
|---|---|---:|
| ReclaML_01_Baseline | Majorité, ComplementNB et SGD-log importés | 3 |
| ReclaML_02_Model_Comparison | Une configuration finale de phase 3 | 16 |
| ReclaML_03_Optimization | Un profil, trois plis, moyenne et écart-type | 15 |
| ReclaML_04_API_Benchmark | Un format HTTP synthétique par modèle | 14 |
| ReclaML_05_RAG_Evaluation | Trois moteurs et une génération complète | 4 |
| ReclaML_06_Reproduction | Vérification et entraînement isolé réels de phase 7 | 1 |

Ouvrir **Runs** dans le deuxième groupe. Dans **Columns**, cocher `val_accuracy`, `val_f1_macro`, `fit_s`, `tfidf_features` et `inference_ms`. Sélectionner LogisticRegression, LogisticRegression-CV et SGD-CV, puis **Compare**. Choisir le F1 macro de validation. Les colonnes Created et Duration concernent l’enregistrement dans MLflow. Les dates de campagne connues figurent dans le tag `campaign_at`. Le commit source désigne la révision contenant les résultats. Pour la reproduction, le commit indique la base de phase 6 et `source_tree` indique l’instantané de l’index au moment de l’essai.

Les mesures de test historique sont préfixées par `test_` et limitées aux choix déjà évalués. Les noms de classes deviennent des clés ASCII pour les métriques. Le rapport original reste dans `evaluation.json`. Les valeurs absentes ne sont pas remplacées par zéro. Les 45 scores de plis sont rattachés à leurs 15 profils. La colonne d’inférence scientifique décrit les prédictions d’un lot déjà vectorisé. La phase 4 décrit des requêtes HTTP complètes sur localhost. Les 14 lignes correspondent à 1 680 requêtes chronométrées hors échauffement.

## Import reproductible

```bash
.venv-ops/bin/python scripts/track.py
.venv-ops/bin/python scripts/verify_mlops.py
```

L’import vérifie le manifeste et utilise un verrou local pour empêcher deux écritures simultanées. Son identité `import_id` est le SHA-256 d’une sérialisation JSON canonique du groupe, du nom, des tags de provenance, des paramètres, des métriques, de l’évaluation et des empreintes des fichiers associés. L’horodatage d’importation et le run ID sont exclus du calcul. Les profils importés sont contrôlés au niveau des métriques, paramètres et artefacts. Une divergence détectée pour une identité existante fait échouer la vérification. Les anciennes versions sont conservées. Une vraie nouvelle campagne doit posséder ses propres résultats approuvés et son manifeste versionné. Le script ne déclenche ni entraînement ni génération.

La première paire d’imports a produit 52 puis 0 créations. L’ajout du résultat de reproduction a créé un seul run de phase 7. Le passage suivant n’a rien créé. L’export [mlflow_runs.csv](../reports/mlflow_runs.csv) associe chaque run à ses identifiants, paramètres et métriques.

Le paramètre de classification `preprocessing_sha256` identifie le nettoyage de référence des phases 1 et 3. La phase 4 a optimisé la recherche des blocs contenant une adresse électronique. Deux tags complémentaires identifient le fichier effectivement utilisé dans les paquets et la reproduction, `serving_clean_sha256` et `refit_clean_sha256`. Ils sont contrôlés en lecture et ne changent pas l’identité historique du run. Les empreintes des partitions recalculées concordent avec la phase 3.

## Deux versions rechargeables

Ouvrir [ReclaML_Classifier](http://127.0.0.1:5001/#/models/ReclaML_Classifier). Les versions 1 et 2 pointent vers leurs propres paquets PyFunc. Chaque paquet contient un manifeste MLmodel, la signature, un exemple fictif, le wrapper Python, le worker, les modules nécessaires au nettoyage et au contrôle et le binaire TF-IDF + classifieur. Le résumé visuel de version peut afficher zéro champ avec un enregistrement via `runs:/`. Dans le run source, ouvrir **Artifacts → signature.json** ou vérifier `model.metadata.signature` dans Python.

```bash
.venv-ops/bin/python - <<'PY'
import sys
sys.path.insert(0, "scripts")
from track import mlflow
import pandas as pd
model = mlflow.pyfunc.load_model("models:/ReclaML_Classifier@champion")
print(model.metadata.signature)
print(model.predict(pd.DataFrame({"text":["My mortgage payment was debited twice."]})))
PY
```

Le processus 3.11 ne désérialise aucun joblib de classification. La méthode de prédiction lance le Python de `.venv-api` avec isolation et des données transmises par l’entrée standard. Définir `RECLAML_API_PYTHON` si l’interpréteur est ailleurs. Le worker embarque le nettoyage de l’API, vérifie le binaire contre le registre embarqué puis appelle la classe d’inférence. Ce mécanisme privilégie la compatibilité et induit un démarrage Python par lot. Les paquets nécessitent donc les deux environnements. L’enregistrement dans MLflow ne transforme pas un paquet inconnu en code sûr. Utiliser uniquement les artefacts locaux contrôlés.

L’entrée est une colonne `text` en anglais. Les huit colonnes de sortie sont `review`, `version`, puis les trois paires `category_i` et `score_i`. Les scores restent indicatifs. Le seuil de démonstration du wrapper est 0,60. Le test de parité couvre les huit familles avec deux formulations chacune et un cas supplémentaire de nettoyage. Le contrôle par alias compare catégories, rangs, scores, version et relecture au service d’origine.

## Promotion et retour arrière

1. Conserver le binaire utilisé et les deux alias actuels. Reproduire la validation et vérifier la qualité sur les classes minoritaires avant toute décision.
2. Enregistrer une nouvelle version explicitement autorisée, valider ses empreintes et sa signature, vérifier sa parité et mesurer ses performances HTTP. Ne pas optimiser sur les performances du test historique.
3. Après approbation, consigner le numéro précédent puis utiliser la gestion des alias du registre. Pour annuler une promotion, réaffecter l’ancien numéro. Le script d’import refuse de déplacer silencieusement un alias existant.
4. FastAPI utilise toujours son propre registre fermé. Seule une intervention distincte permet d’adopter une nouvelle version. Pour les deux versions déjà approuvées, arrêter ReclaML et utiliser `RECLAML_MODEL=sgd bash scripts/start.sh` ou `RECLAML_MODEL=logistic bash scripts/start.sh`. Vérifier `/ready` puis la sonde. Aucun changement n’est requis pour la soutenance.

Voir [les workflows officiels du registre](https://mlflow.org/docs/latest/ml/model-registry/workflow/) et [la documentation des modèles depuis le code](https://mlflow.org/docs/latest/ml/model/models-from-code/).
