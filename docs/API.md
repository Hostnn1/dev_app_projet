# ReclaML — Guide de l’API REST v1

**EMSI Casablanca · Sujet 5 · Walid Faddol et Imane Bellghzal**

Le classifieur oriente une réclamation en anglais vers une famille de produits financiers. Il ne statue pas sur son bien-fondé. L’assistant consulte séparément des documents fictifs en français. L’application ne transfère aucun récit du classifieur vers l’assistant.

## Installation et démarrage

Pour Docker, suivre le [guide rapide](../DEMARRAGE_RAPIDE.md) et utiliser le port 8080. Les commandes ci-dessous concernent le mode Python natif sur le port 8000. Les deux modèles sont fournis sous distribution/. Le jeu de données est inutile pour servir une prédiction. Pour une installation neuve, préparer l’environnement, puis démarrer le serveur.

```bash
python3.14 -m venv .venv-api
source .venv-api/bin/activate
python3 -m pip install -r requirements-api-dev.txt
python3 -m pip check
python3 scripts/release_check.py --install
bash scripts/start.sh
```

Sur le Mac préparé, `bash scripts/start.sh` suffit. Le serveur reste sur 127.0.0.1, port 8000, avec un processus. Le lanceur utilise `requirements.txt` pour l’exécution et ne déclenche aucun entraînement. Le premier téléchargement des dépendances nécessite une connexion. Swagger et ReDoc chargent leurs ressources depuis le serveur local.

- [Application](http://127.0.0.1:8000) · [Swagger](http://127.0.0.1:8000/docs) · [ReDoc](http://127.0.0.1:8000/redoc)
- [Contrat actif](http://127.0.0.1:8000/openapi.json) · [Contrat par défaut exporté](openapi.json)
- [Collection Postman](ReclaML_Postman_Collection.json) · [Rapport de vérification](../reports/phase4_api.md)

Arrêter avec Ctrl+C dans le terminal du serveur. Après toute modification des variables, redémarrer et vérifier `/ready`. La sonde de vie seule ne suffit pas.

## Accès privé

`scripts/key.py` génère une clé aléatoire de 32 octets représentés par 64 chiffres hexadécimaux minuscules. Le fichier local `.env` est limité au propriétaire. Ne jamais le partager. Le fichier [.env.example](../.env.example) indique les paramètres avec une clé vide. Les variables du processus sont prioritaires. Une clé absente, mal formée ou manifestement répétitive empêche le démarrage. La complexité seule ne prouve pas l’aléa, utiliser le générateur.

Dans Swagger, cliquer sur **Authorize**, coller la clé seule, confirmer puis fermer le dialogue. Ouvrir **GET /api/v1/model/info**, choisir **Try it out**, puis **Execute**. Le résultat attendu est HTTP 200. Se déconnecter avec **Logout**. Ne pas projeter la saisie, le curl généré par Swagger ni les outils réseau. Une démonstration publique doit utiliser une clé éphémère. Le lanceur copie la clé sur Mac sauf si `RECLAML_COPY_KEY=0`. Pour la replacer dans le presse-papiers sans l’afficher, depuis la racine :

```bash
.venv-api/bin/python -c 'from src.config import Settings; print(Settings.load().key,end="")' | pbcopy
```

Pour une rotation locale volontaire, arrêter le service. Si une clé provient du système, la renouveler dans le gestionnaire qui l’injecte. Pour la seule clé du fichier local, utiliser les commandes suivantes puis réautoriser les clients. L’ancienne clé sera refusée par le nouveau processus.

```bash
.venv-api/bin/python scripts/key.py --rotate
bash scripts/start.sh
```

## Contrat

| Méthode et chemin | Protection | Objet |
|---|---|---|
| GET /health | Publique | Vie du processus, version ou null |
| GET /ready | Publique | 200 lorsque le modèle est prêt, 503 sinon |
| GET /api/v1/model/info | Clé | Version, algorithme, dimensions, métriques historiques, limites et seuil |
| GET /api/v1/categories | Clé | Noms et descriptions des huit familles |
| POST /api/v1/predict | Clé | Un récit anglais, champ text |
| POST /api/v1/predict/batch | Clé | Liste texts, de 1 à 10 récits anglais, réponse dans le même ordre |
| GET /api/v1/assistant/status | Clé | Présence des modèles locaux, activation et délai client, quota des métadonnées |
| POST /api/v1/ask | Clé | Champ question, de 5 à 500 caractères en français |
| POST /predict et /ask | Clé | Alias obsolètes pour clients historiques |
| GET /docs, /redoc, /openapi.json | Publique | Swagger, ReDoc et schéma OpenAPI |

Les POST exigent `application/json` en UTF-8, sans compression, sans champs surnuméraires ni clés dupliquées. Le corps entier est limité à **524 288 octets**, y compris en transfert fragmenté. Chaque récit v1 contient 15 à 10 000 caractères après retrait des espaces extérieurs. L’alias historique conserve 6 000 caractères. La [nouvelle interface](INTERFACE.md) utilise la limite de la v1. Le texte nettoyé doit compter au moins 15 caractères et activer deux variables distinctes. La langue n’est pas détectée automatiquement. Aucun texte trop long n’est tronqué. Un seul élément invalide entraîne un rejet complet du lot.

**Résultat individuel.** Les champs `category` et `score` reprennent le premier élément de `top3`, trois catégories différentes triées par score décroissant. Les scores de ces trois classes ne somment pas nécessairement à 1 car cinq classes ne sont pas affichées. `review` vaut vrai si le premier score est strictement inférieur à `threshold`. Ce drapeau suggère une relecture humaine sans créer de file d’attente. Les scores ne garantissent aucune décision individuelle. `version` correspond aux 12 premiers caractères SHA-256 de l’artefact approuvé.

Le lot place ces éléments dans `results`. L’identifiant `request_id` et `processing_ms` sont communs au lot. Le temps du service exclut transport, validation HTTP et sérialisation. Toutes les réponses portent `X-Request-ID`. L’assistant répond avec `mode`, `answer` et `sources`. La génération locale est activée par défaut. Les modes sont `rag` (synthèse générée acceptée par les contrôles), `extrait` (passage original) et `abstention` (aucune source). Chaque source contient `id`, `document`, `section`, `title`, `excerpt` et `sha256`. Les champs `method`, `fallback`, `search_ms` et `generation_ms` décrivent le chemin réellement suivi. Une durée de génération non nulle peut inclure une tentative rejetée. Seul le mode `rag` indique qu’une synthèse a été rendue.

La réponse HTTP est du JSON par défaut. L’en-tête exact `Accept: application/x-ndjson` demande une ligne JSON par étape sur les deux routes documentaires. Le champ `stage` vaut `search`, éventuellement `generation`, puis `result`. Seul le dernier événement fournit `data`, la réponse complète validée. Un flux interrompu doit être signalé comme échec. Le délai de l’assistant est fourni par `GET /api/v1/assistant/status` dans `timeout_s` (65 s par défaut). Voir [l’architecture et les limites du RAG](RAG.md).

## Essais avec curl

Ouvrir un deuxième terminal à la racine. Employer un shell privé sans traçage, sans option verbose et sans capture de l’environnement. Les exemples ci-dessous injectent la clé dans l’en-tête via l’entrée standard de curl, sans la placer dans les arguments de la commande.

```bash
set +x
export BASE_URL=http://127.0.0.1:8000
export API_KEY="$(.venv-api/bin/python -c 'from src.config import Settings; print(Settings.load().key,end="")')"
reclaml_curl() {
  printf 'X-API-Key: %s\n' "$API_KEY" | curl --noproxy '*' -sS -H @- "$@"
}
curl --noproxy '*' -sS "$BASE_URL/ready"
curl --noproxy '*' -sS -i "$BASE_URL/api/v1/model/info"
reclaml_curl "$BASE_URL/api/v1/model/info"
reclaml_curl "$BASE_URL/api/v1/categories"
reclaml_curl "$BASE_URL/api/v1/predict" -H 'Content-Type: application/json' \
  -d '{"text":"My mortgage lender charged me twice for my monthly mortgage payment."}'
reclaml_curl "$BASE_URL/api/v1/predict/batch" -H 'Content-Type: application/json' \
  -d '{"texts":["My checking account is locked.","My student loan balance is wrong."]}'
reclaml_curl "$BASE_URL/api/v1/ask" -H 'Content-Type: application/json' \
  -d '{"question":"Quel est le délai de remboursement après acceptation ?"}'
```

Le deuxième appel, volontairement sans authentification, doit produire HTTP 401. Le suivant doit produire HTTP 200.

## Exemple Python avec HTTPX

Dans le même terminal, après avoir chargé les deux variables précédentes, exécuter ce bloc.

```bash
.venv-api/bin/python - <<'PY'
import os
import httpx

with httpx.Client(base_url=os.environ["BASE_URL"], trust_env=False,
                  headers={"X-API-Key": os.environ["API_KEY"]}, timeout=10) as client:
    response = client.post("/api/v1/predict",
                           json={"text":"My credit report contains an incorrect account."})
    response.raise_for_status()
    data = response.json()
    print(data["category"], data["score"], data["review"], data["request_id"])
PY
unset API_KEY
```

## Import Postman

1. Dans l’application de bureau, choisir **Import** et sélectionner `docs/ReclaML_Postman_Collection.json`.
2. Vérifier la variable `base_url` sur 127.0.0.1. Utiliser un environnement local privé pour `api_key`, de type secret, sans valeur partagée ni synchronisation. Le fichier exporté contient une valeur vide.
3. Exécuter **Vérifier la disponibilité du classifieur**, puis **Identifier le modèle actif** et une prédiction. Les routes protégées héritent de l’en-tête de la collection.
4. Pour reproduire le 401, sélectionner **No Auth** pour une requête protégée. Ne jamais exporter un environnement contenant la clé.

## Erreurs et quotas

Le JSON d’erreur contient `code`, `message`, `request_id` et `detail` pour l’ancienne interface. Utiliser le code stable pour les traitements automatisés et l’identifiant pour le diagnostic. Aucune trace interne n’est communiquée.

| HTTP | Code | Conduite à tenir |
|---|---|---|
| 400 | bad_request | Vérifier le JSON, son encodage et les doublons de champs |
| 401 | unauthorized | Vérifier l’unique en-tête X-API-Key |
| 403 | forbidden | Utiliser le serveur local et la même origine |
| 404 / 405 | not_found / method_not_allowed | Corriger le chemin ou la méthode |
| 413 | body_too_large | Réduire le corps ou fractionner le lot |
| 415 | unsupported_media | Utiliser le type JSON accepté |
| 422 | invalid_input / unusable_text | Corriger le schéma, la longueur ou les précisions du récit |
| 429 | rate_limited | Attendre le délai Retry-After en secondes |
| 500 | internal_error | Transmettre seulement l’identifiant de requête au responsable |
| 503 | not_ready | Vérifier la version, l’intégrité et la présence du modèle, puis redémarrer |

| Variable | Valeur par défaut | Effet |
|---|---:|---|
| RECLAML_MODEL | logistic | Sélection du fichier approuvé, logistic ou sgd |
| RECLAML_THRESHOLD | 0.60 | Seuil indicatif entre 0 et 1 |
| RECLAML_PREDICT_RPM | 60 | Prédictions individuelles par minute |
| RECLAML_BATCH_RPM | 10 | Lots par minute |
| RECLAML_ASK_RPM | 10 | Questions par minute |
| RECLAML_INFO_RPM | 60 | Informations et catégories par minute |

Les fenêtres glissantes de 60 secondes sont partagées par tous les clients d’un même processus. Les alias consomment le même quota. Les authentifications refusées disposent d’un compteur séparé de 30 par minute. Les contrôles de transport interviennent avant ces compteurs. Les sondes et les fichiers publics ne sont pas limités par ces quotas. Les compteurs disparaissent au redémarrage et ne sont pas mutualisés entre processus.

## Retour au modèle historique

Après Ctrl+C, lancer une seule des commandes suivantes selon la version voulue.

```bash
RECLAML_MODEL=sgd bash scripts/start.sh
```

Attendre `GET /ready` et vérifier la version `c59f63846f98`. Pour revenir au candidat, arrêter à nouveau puis lancer la commande suivante et attendre `32df0cd2539f`.

```bash
RECLAML_MODEL=logistic bash scripts/start.sh
```

Le registre de `src/ml_service.py` associe chaque chemin autorisé à sa propre empreinte, son type et ses contraintes. Le service vérifie les octets avant désérialisation et effectue une prédiction de contrôle au démarrage. En cas d’échec, la vie HTTP reste visible et la disponibilité retourne 503. Aucune substitution ni réécriture d’artefact n’est effectuée. La vérification repose sur la confiance dans le code du registre. Un joblib de provenance inconnue peut exécuter du code au chargement. Voir [la documentation scikit-learn sur la persistance](https://scikit-learn.org/stable/model_persistence.html).

## Portée de la sécurité

La démonstration utilise une origine locale unique. La politique CORS n’accorde aucun accès interorigine. Le middleware rejette les origines étrangères et limite les hôtes. Les journaux JSON sont envoyés sur stdout, sans adresse IP, URL complète, en-têtes ni contenus. Démarrer avec le lanceur pour désactiver les journaux d’accès Uvicorn et la confiance dans les en-têtes de proxy.

Une diffusion publique nécessiterait HTTPS obligatoire, gestion des identités et révocation individuelle, limitation distribuée, protection en amont contre les connexions lentes, validation des hôtes et réglages du proxy. Les ressources de documentation restent locales. Les pages de documentation autorisent des scripts intégrés pour les initialiser. Réexaminer cette politique et l’exposition de la documentation avant publication. Voir [les recommandations de sécurité REST de l’OWASP](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html).
