<img src="web/logo.svg" alt="Logo ReclaML" width="72">

# ReclaML

**Orienter une réclamation en anglais vers l’une de huit familles de produits et retrouver en français la règle applicable chez Noria Démo.**

Walid Faddol et Imane Bellghzal · EMSI Casablanca · 5ᵉ année ingénieur Intelligence Artificielle et Data · 2026–2027

Développement et déploiement d’applications intelligentes · Sujet 5 · Version 1.0.0

![Python](https://img.shields.io/badge/Python-3.14-375b85) ![FastAPI](https://img.shields.io/badge/FastAPI-0.137.2-087360) ![Docker](https://img.shields.io/badge/Docker-Compose-2563eb) [![Version](https://img.shields.io/badge/Release-v1.0.0-4f46e5)](RELEASE_NOTES.md) [![CI](https://img.shields.io/badge/GitHub_Actions-workflow-334155)](.github/workflows/ci.yml) [![GHCR](https://img.shields.io/badge/GHCR-configuration-334155)](.github/workflows/docker-publish.yml)

## Démarrage rapide avec Docker

Après extraction de l’archive ou sélection du tag `v1.0.0`, ouvrir un terminal dans le dossier contenant `compose.yaml`. Avec Docker Desktop démarré en mode conteneurs Linux, lancer ces commandes. Aucun Python hôte, compte cloud, entraînement, téléchargement Kaggle ou accès DVC n’est nécessaire.

```sh
docker compose -f compose.yaml -f compose.build.yaml build app
docker compose up -d --wait --wait-timeout 120
docker compose exec -T app python probe.py
```

**Copier la clé locale**, puis ouvrir [ReclaML](http://127.0.0.1:8080). La clé est générée à la première utilisation. Sur Mac, utiliser la première ligne. Sur Windows PowerShell, utiliser la deuxième. Sur Linux avec Wayland, utiliser la troisième.

```sh
docker compose exec -T app cat /run/secrets/api_key | pbcopy
docker compose exec -T app cat /run/secrets/api_key | Set-Clipboard
docker compose exec -T app cat /run/secrets/api_key | wl-copy
```

Sous X11, remplacer `wl-copy` par `xclip -selection clipboard`. Coller dans le champ masqué, ouvrir **Classification**, choisir **Insérer un exemple** puis classer. Éviter de partager l’écran pendant l’authentification. Remplacer ensuite le contenu du presse-papiers. Pour arrêter, utiliser `docker compose --profile "*" stop`.

[Guide du professeur](DEMARRAGE_RAPIDE.md) · [Déploiement](docs/DEPLOIEMENT.md) · [API](docs/API.md) · [Interface](docs/INTERFACE.md) · [Dépannage](docs/TROUBLESHOOTING.md)

## Fonctionnalités

L’application classe un récit ou un [lot CSV de démonstration](web/exemple.csv). Elle présente les trois meilleures familles, leurs scores indicatifs et une recommandation de relecture lorsque le premier score est inférieur à 60 %. Le tableau de bord et l’historique ne comptent que la session en cours. L’assistant traite séparément les questions sur des documents fictifs.

| Classement individuel | Réponse documentée |
|---|---|
| ![Résultat sur un exemple fictif](reports/screenshots/phase8/04_resultat.png) | ![Source V3 affichée](reports/screenshots/phase6/04_source.png) |

## Architecture

```mermaid
flowchart LR
  U[Navigateur] -->|localhost 8080| I[Relais TCP]
  I -->|réseau privé 8000| A[FastAPI et interface]
  K[Initialisation de la clé] --> V[(Volume privé)]
  V -->|lecture seule| A
  A --> M[TF-IDF et régression logistique]
  A --> R[Recherche FAQ et CGV]
  R -->|boucle locale partagée| O[Ollama facultatif]
  D[Téléchargement initial] --> H[Contrôle SHA-256]
  H -->|volume de poids vérifié| O
  C[Catalogue CSV] --> T[Import des métriques]
  T --> F[MLflow facultatif]
  U -->|localhost 5002| F
  F --> S[(Stockage du suivi)]
```

L’inférence utilise Python 3.14, FastAPI, scikit-learn 1.9.0, NumPy et SciPy. Le navigateur charge les modules JavaScript, polices, icônes et documentation depuis le serveur. Le suivi natif utilise Python 3.11. Le registre MLflow n’intervient pas dans la décision HTTP.

## Données et résultats scientifiques

Le corpus provient du CFPB, via la [copie Kaggle](https://www.kaggle.com/datasets/selener/consumer-complaint-database). Sur 1 282 355 lignes, 383 564 contiennent un récit. Le regroupement, la normalisation, le filtrage des textes courts, la déduplication et l’exclusion des contradictions laissent 358 785 récits. L’échantillon stratifié de 120 000 observations utilise la graine 42 et trois partitions disjointes de 84 000, 18 000 et 18 000 récits.

| Mesure | Résultat | Périmètre |
|---|---:|---|
| F1 macro du candidat optimisé | 82,11 % | Validation |
| Exactitude | 84,47 % | Test historique |
| F1 macro | 82,05 % | Test historique |
| Couverture au seuil de 60 % | 81,48 % | Validation |
| Exactitude des cas acceptés | 91,12 % | Sous-ensemble accepté en validation |

Le modèle retenu est une régression logistique avec `C=2` sur 90 000 variables TF-IDF, unigrammes et bigrammes. Le vocabulaire a été ajusté sur l’entraînement. Le test historique avait déjà servi au SGD. Il ne mesure donc pas la généralisation sur une population externe indépendante.

[Préparation](reports/phase2_eda.md) · [Comparaison des 16 configurations](reports/model_comparison.csv) · [Résultats ML](reports/phase3_results.json) · [Étude du seuil](reports/phase4_study.json) · [Intégrité des modèles](distribution/README.md)

## Utiliser GHCR après publication

Aucune URL de propriétaire n’est présumée. Une fois le package accessible, remplacer `proprietaire` par le compte GitHub en minuscules. Dans un terminal Bash, utiliser les commandes suivantes à la place de la construction.

```bash
export RECLAML_IMAGE=ghcr.io/proprietaire/reclaml:v1.0.0
docker compose pull
docker compose up -d --wait --wait-timeout 120
```

Sous PowerShell, utiliser `$env:RECLAML_IMAGE="ghcr.io/proprietaire/reclaml:v1.0.0"`. Garder cette variable pour les commandes suivantes. Une autre possibilité consiste à définir cette seule ligne dans un fichier local `.env`, sans clé. Le workflow prévoit également `1.0.0`, `latest` et `sha-<commit>`. Pour une remise évaluée, préférer le tag de version puis vérifier le digest du registre.

## Démarrage complet, assistant et suivi

Après préparation de l’image par l’une des deux voies précédentes, lancer en une commande les profils optionnels.

```sh
docker compose --profile rag --profile ops up -d
```

Le service de préparation télécharge BGE-M3 et Qwen2.5 3B depuis le registre Ollama dans un volume dédié, soit environ 3,09 Go de paramètres au total. Les images s’ajoutent à ce volume. Ne pas interrompre le premier téléchargement. Vérifier `docker compose --profile "*" ps -a`. Attendre que le service Ollama soit sain, puis exécuter `docker compose exec -T app python probe.py --rag`. Cette sonde exige une génération effective.

**Question proposée** — Quel est le délai de remboursement après acceptation ? Vérifier dans la CGV V3 la règle des sept jours ouvrés après approbation écrite. Une question sur la météo doit entraîner une abstention.

Le [RAG](docs/RAG.md) recherche des passages parmi 22 rubriques de FAQ et 14 articles de CGV. Sans Ollama, la recherche lexicale fournit des extraits ou s’abstient. Les 33 décisions documentaires correctes sur 40 concernent le choix des sources. Sur les 17 synthèses acceptées, 10 satisfont les trois critères de la [revue assistée par IA](reports/phase6_review.csv). Il n’existe pas de note humaine indépendante. [Analyse des erreurs](reports/phase6_rag.md).

## API sécurisée

Ouvrir [Swagger](http://127.0.0.1:8080/docs) ou [ReDoc](http://127.0.0.1:8080/redoc). Dans Swagger, cliquer sur **Authorize**, coller la clé seule, puis essayer `POST /api/v1/predict`. Ne pas projeter la commande curl générée.

```json
{"text":"My mortgage lender charged me twice for my monthly mortgage payment."}
```

La catégorie attendue est « Prêt immobilier ». Le lot `POST /api/v1/predict/batch` reçoit un tableau `texts` de 1 à 10 récits anglais de 10 000 caractères maximum chacun. Les requêtes protégées sans en-tête `X-API-Key` reçoivent HTTP 401. [Contrat OpenAPI](docs/openapi.json) · [Collection Postman](docs/ReclaML_Postman_Collection.json).

## MLflow, DVC et notebooks

Ouvrir [MLflow](http://127.0.0.1:5002) après import. Les six expériences et 53 exécutions sont des copies de paramètres et de métriques historiques. Le [catalogue](reports/mlflow_runs.csv) reste lisible sans serveur. Les alias du registre de recherche et les preuves de restauration sont décrits dans [MLOps](docs/MLOPS.md). La reproduction complète par [DVC](docs/DVC.md) demande des ressources supplémentaires.

| Notebook exécuté | Objet |
|---|---|
| [01](notebooks/01_EDA_Preprocessing.ipynb) | Qualité, regroupement et partitions |
| [02](notebooks/02_Model_Training_Evaluation.ipynb) | Modèles, optimisation et erreurs |
| [03](notebooks/03_RAG_Assistant_Evaluation.ipynb) | Recherche et évaluation documentaire |
| [04](notebooks/04_MLOps_MLflow_DVC.ipynb) | Registre, suivi et restauration |

## Vérifier le projet

Les tests portables utilisent Python 3.14 et Node.js 24. Dans un environnement virtuel neuf, depuis un clone Git, lancer ce bloc. La dernière commande demande l’application Docker active.

```bash
python3 -m pip install -r requirements-api-dev.txt -r requirements-ml.txt
python3 scripts/release_check.py --scan --install
python3 -m unittest discover -v
node --check web/app.js
node --test tests/*.test.mjs
python3 scripts/verify_phase6.py
python3 scripts/check_delivery.py
```

La [CI](.github/workflows/ci.yml) teste la distribution minimale. Les contrôles avec Ollama, DVC complet, MLflow natif et Chrome sont séparés. Les [108 contrôles de phase 8](reports/phase8_verification.json) appartiennent à la campagne historique.

## Organisation et exploitation

| Dossier | Contenu |
|---|---|
| `src/`, `web/` | API, services, interface et licences tierces |
| `deploy/`, `distribution/` | Entrées Docker, contrôles et deux modèles approuvés |
| `scripts/`, `tests/` | Lancement, analyses et vérifications |
| `knowledge/`, `evaluation/` | FAQ, CGV et questions fictives annotées |
| `data/`, `models/` | Pointeurs DVC, sans stockage privé |
| `reports/`, `notebooks/`, `docs/` | Mesures, figures, preuves et procédures |
| `.github/workflows/` | Contrôles et publication sur tag stable |

Pour reprendre après arrêt, relancer la commande `up` du mode choisi. `docker compose --profile "*" down` retire les conteneurs et les réseaux de ce projet en conservant les volumes. Pour changer les ports, consulter le [dépannage](docs/TROUBLESHOOTING.md).

## Limites et références

L’application est destinée à une démonstration locale. Les récits sont en anglais, les catégories minoritaires sont moins bien reconnues et les réponses peuvent être incomplètes. Avant usage réel, il faudrait une évaluation externe, une supervision de la dérive, une étude multilingue et une revue humaine de l’assistant. Les conditions de Noria Démo sont fictives.

Projet réalisé par **Walid Faddol et Imane Bellghzal** à l’EMSI Casablanca. [Base du CFPB](https://www.consumerfinance.gov/complaint/data-use/) · [Scikit-learn](https://scikit-learn.org/stable/) · [RAG, Lewis et al.](https://arxiv.org/abs/2005.11401) · [Éléments tiers et limites de diffusion](distribution/README.md). Aucune licence globale de redistribution n’est accordée par cette livraison.
