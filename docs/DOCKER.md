# Architecture Docker de la livraison

Projet Compose par défaut `reclaml-release`. Pour tester en parallèle, définir par exemple dans `.env` les trois variables suivantes.

```ini
COMPOSE_PROJECT_NAME=reclaml-essai
RECLAML_PORT=18080
RECLAML_TRACK_PORT=15002
```

| Service | Responsabilité | Accès |
|---|---|---|
| keygen | Crée une clé aléatoire de 32 octets une seule fois | Sans réseau, volume credentials |
| app | FastAPI, ressources web et modèles locaux | Port interne 8000, réseau privé |
| ingress | Relais TCP à destination fixe | Boucle locale 8080 |
| storage | Prépare les permissions des volumes facultatifs | Sans réseau |
| fetch | Télécharge deux modèles officiels à la première utilisation | Réseau temporaire de téléchargement, sans clé ni données |
| verify-weights | Vérifie chaque manifeste et chaque couche, refus sur divergence | Sans réseau, volume en lecture seule |
| ollama | Embeddings et génération locale | Partage la pile réseau de app, écoute sur 127.0.0.1:11434 |
| mlflow | Serveur de consultation facultatif | Boucle locale 5002, volume tracking |
| import-metrics | Importe le CSV et vérifie les 53 jeux de paramètres et métriques | Partage la pile réseau de mlflow |

Les profils `rag` et `ops` se combinent ou s’activent séparément. Les tâches ponctuelles doivent se terminer avec le code 0. Les opérations de préparation ont des droits minimaux sur les volumes. Les services applicatifs utilisent l’UID 10001, un système de fichiers en lecture seule, des répertoires temporaires et aucune capability. L’index des documents est temporaire. L’accès à Docker confère des privilèges importants, notamment l’accès à la clé. Ne pas ouvrir les ports à Internet.

Le [Dockerfile](../Dockerfile) construit une seule image ReclaML partagée. Les deux modèles sont installés sous les chemins attendus par l’API. [Les contraintes Linux](../deploy/constraints.txt) complètent les versions directes. Les références épinglées de Python 3.14.5, Ollama 0.40.21 et MLflow 3.19.0 désignent des index multiarchitectures. Le service d’inférence n’installe ni DVC ni MLflow. [Buildx multiplateforme](https://docs.docker.com/build/ci/github-actions/multi-platform/).

## Périmètre des essais locaux

Les builds Linux ARM64 et AMD64 chargent les deux artefacts. Sur Apple Silicon, les sondes HTTP ont été contrôlées nativement pour ARM64 et sous émulation pour AMD64. Les deux architectures ont également été trouvées dans les trois index d’images de base. Le contrôle de génération réelle avec Qwen et BGE-M3 concerne ARM64 uniquement. Le test local ne valide ni le téléchargement GHCR de ReclaML ni le matériel du destinataire.

## Variante native facultative

En mode avancé sur Docker Desktop uniquement, `docker compose -f compose.yaml -f compose.native.yaml up -d` offre un relais vers un Ollama hôte accessible par `host.docker.internal`. Ne pas le combiner avec le profil rag. Le mode autonome reste la voie de référence. Le relais natif ne justifie aucune ouverture d’Ollama sur le réseau local.

Pour reconstruire utiliser uniquement le fichier de surcharge `compose.build.yaml` avec `build app`. Utiliser ensuite le fichier principal pour lancer les services. L’image locale par défaut est `reclaml-local:1.0.0`. Après publication, `RECLAML_IMAGE` sélectionne l’image GHCR, de préférence identifiée par son digest.

La session web et la clé ne sont pas conservées dans le navigateur après déconnexion. Pour une rotation sans destruction de données, utiliser un nouveau nom de projet Compose et arrêter l’ancienne pile. Cette méthode crée également de nouveaux volumes de suivi et de poids. Pour les commandes d’exploitation, voir [Déploiement](DEPLOIEMENT.md).
