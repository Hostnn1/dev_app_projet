# ReclaML v1.0.0 • Guide du professeur

**Walid Faddol et Imane Bellghzal** · EMSI Casablanca · Intelligence Artificielle et Data · 2026–2027

## 1. Préparer la machine

Installer [Docker Desktop](https://docs.docker.com/desktop/) sur macOS ou Windows, choisir les conteneurs Linux et démarrer Docker. Sur Linux, Docker Engine avec les plugins Compose et Buildx convient également. Vérifier `docker version`, `docker compose version` et `docker buildx version`. Prévoir Internet pour la préparation. Le mode minimal permet de classer et de consulter des extraits. Le mode complet ajoute la génération locale et MLflow.

Extraire le ZIP et ouvrir un terminal dans le dossier contenant `compose.yaml`. Si le dépôt a été publié, on peut à la place cloner la version, en remplaçant `PROPRIETAIRE`.

```sh
git clone https://github.com/PROPRIETAIRE/ReclaML.git
cd ReclaML
git checkout v1.0.0
```

## 2. Préparer l’image par une seule des deux voies

**À partir du ZIP ou du clone, y compris avant publication**

```sh
docker compose -f compose.yaml -f compose.build.yaml build app
```

**À partir de GHCR, uniquement après publication et autorisation de lecture**

Dans le dossier du projet, créer un fichier texte `.env` avec la ligne `RECLAML_IMAGE=ghcr.io/proprietaire/reclaml:v1.0.0`. Remplacer `proprietaire` par le compte GitHub en minuscules. N’y mettre aucune clé. Exécuter `docker compose pull`. Pour revenir à la construction locale, retirer cette ligne et désactiver toute variable du même nom dans le terminal.

## 3. Lancer le mode minimal

```sh
docker compose up -d --wait --wait-timeout 120
docker compose ps
docker compose exec -T app python probe.py
```

Attendre les états `healthy` pour app et ingress. Le générateur de clé se termine normalement avec le code 0. Ouvrir [l’application](http://127.0.0.1:8080). Choisir une seule commande pour copier la clé, sans afficher la partie gauche séparément.

| Système | Commande |
|---|---|
| macOS | `docker compose exec -T app cat /run/secrets/api_key \| pbcopy` |
| Windows PowerShell | `docker compose exec -T app cat /run/secrets/api_key \| Set-Clipboard` |
| Linux Wayland | `docker compose exec -T app cat /run/secrets/api_key \| wl-copy` |
| Linux X11 | `docker compose exec -T app cat /run/secrets/api_key \| xclip -selection clipboard` |

Coller la clé dans le champ masqué. Effacer le presse-papiers après usage et ne pas enregistrer la clé dans un document. Dans **Classification**, saisir « My mortgage lender charged me twice for my monthly mortgage payment. ». La famille attendue est **Prêt immobilier**. Pour le lot, utiliser [les huit exemples](web/exemple.csv).

Ouvrir [Swagger](http://127.0.0.1:8080/docs), choisir **Authorize** et coller la clé seule. Tester `POST /api/v1/predict`. Fermer la session après usage. Éviter les captures après autorisation.

## 4. Ajouter le bonus et le suivi

```sh
docker compose --profile rag --profile ops up -d
docker compose --profile "*" ps -a
```

Le service `fetch` télécharge environ 3,09 Go de poids, en plus des images. Les durées varient selon le réseau. Attendre le code 0 pour `fetch`, `verify-weights` et `import-metrics` puis l’état sain d’Ollama et MLflow. Ouvrir [MLflow](http://127.0.0.1:5002), rubrique Experiments. Pour consulter seulement les métriques, utiliser `docker compose --profile ops up -d`.

Dans **Assistant documentaire**, demander « Quel est le délai de remboursement après acceptation ? ». Déplier la source CGV V3, sept jours ouvrés après approbation écrite. Le badge **Réponse générée** confirme la génération. En cas de doute, lancer `docker compose exec -T app python probe.py --rag`. Un extrait direct ne valide pas le LLM.

## 5. Arrêter ou dépanner

```sh
docker compose --profile "*" stop
```

Pour redémarrer, relancer le `up` du mode voulu. Si le port est occupé, définir `RECLAML_PORT=18080` ou `RECLAML_TRACK_PORT=15002` dans `.env` et adapter les adresses. Si l’image est introuvable, reprendre la voie ZIP. Une erreur 401 demande de recopier la clé de ce projet. Voir le [dépannage](docs/TROUBLESHOOTING.md).
