# DVC • Données et reproduction

Le [manifeste historique](../reports/artifacts_manifest.json) identifie 26 ressources DVC. Les trois pointeurs couvrent l’archive brute, le SGD et l’ensemble des expériences de phase 3. [Les modèles distribués](../distribution/README.md) permettent l’inférence immédiatement. Le dépôt Git ne contient pas les 24 fichiers supplémentaires indispensables à une restauration complète. Aucune destination DVC personnelle ou distante n’est livrée.

## Obtenir le corpus à part

Télécharger la [Consumer Complaint Database](https://www.kaggle.com/datasets/selener/consumer-complaint-database) selon ses conditions. Conserver le ZIP contenant rows.csv sans le recompresser. Vérifier la révision avant import. Une version plus récente peut différer, même avec le même nom.

```bash
python3.14 scripts/import_data.py "/chemin/vers/complaints.zip"
```

SHA-256 attendu : `a2ee5d14aae1dba483e70ae94a96af7f401a09fb1011028f44bc59a32138f453`. Le script contrôle la copie dans data/raw. Ne pas utiliser une autre archive pour annoncer une reproduction exacte.

## Lire le graphe et les métriques

```bash
bash scripts/install_ops.sh
export DVC_NO_ANALYTICS=1
.venv-ops/bin/dvc dag
.venv-ops/bin/dvc metrics show
.venv-ops/bin/dvc status
```

Des fichiers manquants sont attendus sur un clone destiné à l’inférence. Le fichier dvc.lock reste le verrou historique. Les métriques dans reports/ops sont consultables directement.

## Restauration complète sur un poste de recherche

Dans un clone distinct, avant toute copie des deux modèles, obtenir du responsable une copie autorisée des objets DVC. Après installation des environnements, définir `RECLAML_DVC_STORE` avec le chemin absolu vers cette copie locale. L’alias historique `mac` désigne ici ce dossier configuré sur le nouveau poste. Le créer vide ne fournit aucun objet.

```bash
export RECLAML_DVC_STORE="/chemin/absolu/vers/stockage"
bash scripts/dvc_local.sh configure
bash scripts/dvc_local.sh pull
bash scripts/dvc_local.sh status
```

Les étapes ci-dessous exigent les objets complets et les environnements décrits dans [MLOps](MLOPS.md). Le script de restauration isolée vérifie également le registre natif et demande le serveur de suivi configuré.

## Vérification du pipeline


```bash
export DVC_NO_ANALYTICS=1
.venv-ops/bin/dvc status
.venv-ops/bin/dvc dag
.venv-ops/bin/dvc metrics show
.venv-ops/bin/dvc repro --dry
.venv-ops/bin/dvc repro
```

| Étape | Travail réellement exécuté |
|---|---|
| dataset | Empreinte SHA-256 et taille de la source |
| classification | Validation des expériences de phase 3, contrôle des deux paires et des paramètres approuvés |
| partitions | Reconstruction en flux, stratification, empreintes et recalcul des six indicateurs de validation du modèle actif |
| documents | Cohérence FAQ et CGV, références, jeux de questions, verrou et résultats de phase 6, sans appeler Ollama |
| metrics | Export de l’accuracy et du F1 macro de validation, des décisions documentaires et des citations valides |

Les paramètres de `params.yaml` décrivent une référence figée. Les contrôles comparent ces paramètres au code et aux objets réels et refusent les divergences. Le stage partitions utilise les fonctions d’origine, y compris leur graine fixe. Les modifier librement ne constitue pas une nouvelle expérience validée. Les commandes utilisent `.venv-api/bin/python` depuis la racine. Le premier essai à blanc avant création des sorties intermédiaires peut échouer faute de dépendance. Contrôler les commandes du YAML et le DAG avant la première exécution effective. Les passages suivants ignorent les étapes inchangées. Le [verrou DVC](../dvc.lock) provient d’une exécution effective sans forcer de statut.

## Reproduction d’entraînement sur demande

```bash
.venv-ops/bin/python scripts/restore_ops.py --fit --output ".ops/essai-$(date +%Y%m%d-%H%M%S).json"
```

Cette commande ajoute à la restauration un seul ajustement avec les paramètres de la logistique optimisée dans la copie temporaire. Elle réapprend le TF-IDF sur les 84 000 observations d’entraînement, compare probabilités et étiquettes sur la validation, puis conserve un binaire distinct dans `.ops/refits/<sha256>/`. Elle n’écrit pas de nouveau run MLflow automatiquement. L’entraînement est volontairement séparé de `dvc repro`. Aucun GridSearchCV et aucun recalcul des performances de test. La [preuve de phase 7](../reports/phase7_restoration.json) retrace l’essai effectué.

Voir également [la commande DVC repro](https://dvc.org/doc/command-reference/repro).
