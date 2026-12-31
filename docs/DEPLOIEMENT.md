# Procédure de déploiement • ReclaML 1.0.0

EMSI Casablanca · Walid Faddol et Imane Bellghzal · Sujet 5

## Installation

Le [guide pas à pas](../DEMARRAGE_RAPIDE.md) couvre l’archive, Git, la récupération depuis GHCR après publication, les presse-papiers et les premiers tests. Les commandes se lancent à la racine avec un moteur Docker Linux récent, Compose v2.24 ou plus récent et Buildx. Prévoir les ports de boucle locale 8080 et 5002. Budget conseillé pour une démonstration complète, 16 Go de RAM hôte et 20 Go de disque libre. Ce sont des marges de préparation, pas des minima mesurés.

## 1. Contrôler la livraison

Comparer le SHA-256 de l’archive avec la somme communiquée de manière indépendante. Utiliser `shasum -a 256 ReclaML-v1.0.0.zip` sur Mac ou `Get-FileHash ReclaML-v1.0.0.zip` sous PowerShell. Dans le clone, vérifier `git describe --tags --exact-match` et `git rev-parse HEAD`. Le tag annoté fournit un repère de version, sans signature cryptographique. Éviter tout fichier joblib obtenu séparément.

```sh
docker compose --profile "*" config --quiet
docker compose -f compose.yaml -f compose.build.yaml build app
docker compose up -d --wait --wait-timeout 120
docker compose exec -T app python probe.py
```

Les dépendances Linux sont figées. Docker vérifie les deux SHA-256 avant de charger chaque paire de modèles. L’image ne contient ni le corpus, ni les notebooks, ni les bases MLflow, ni le secret local. Aucun modèle n’est entraîné pendant le build. En cas de divergence, interrompre le déploiement et récupérer l’archive approuvée.

## 2. Contrôler le service

Visiter [health](http://127.0.0.1:8080/health), [ready](http://127.0.0.1:8080/ready), [Swagger](http://127.0.0.1:8080/docs) et [ReDoc](http://127.0.0.1:8080/redoc). La sonde de disponibilité doit indiquer `32df0cd2539f` pour le candidat. Avec Python 3.11 ou plus récent, `python3 scripts/check_delivery.py` lit le port effectivement publié, teste 401, 422, 200, lot, citation et abstention. La commande n’utilise aucun paquet tiers.

![Exemple synthétique de classement](../reports/screenshots/phase8/04_resultat.png)

## 3. Compléter l’installation

```sh
docker compose --profile rag --profile ops up -d
docker compose --profile "*" ps -a
docker compose --profile rag logs --tail 3 fetch
docker compose --profile ops logs --tail 1 import-metrics
docker compose exec -T app python probe.py --rag
```

Attendre la fin de l’import et du téléchargement avant la dernière sonde. Les poids sont persistants. MLflow sur 5002 importe les statistiques dans un espace distinct. Pour le registre natif et les notebooks, consulter [MLOps](MLOPS.md). Ne pas confondre la réponse par extrait et une génération Qwen.

## 4. Arrêt et retour arrière

Utiliser `docker compose --profile "*" stop` pour suspendre les services. Relancer le `up` du mode souhaité pour appliquer la configuration. `restart` ne recharge pas les changements de variables. `down` sans option de volume retire les conteneurs et réseaux du projet. Ne pas utiliser `-v`. Passer du mode complet au mode minimal avec `docker compose --profile "*" down` puis `docker compose up -d`.

Pour revenir au SGD, arrêter la pile, définir `DOCKER_CLASSIFIER=sgd` dans le fichier local `.env` et relancer. Vérifier `c59f63846f98` sur la sonde de disponibilité. Revenir ensuite à `logistic` et vérifier la version active. Pour une révision logicielle antérieure, conserver un clone et le digest déjà éprouvé dans un autre projet Compose. Ne pas écraser les volumes d’un déploiement plus récent.

## 5. Préparer une démonstration hors connexion

Télécharger toutes les images et les poids sur la machine de démonstration. Tester une réponse générée. Conserver les volumes et images. Après cette préparation, `docker compose --profile rag --profile ops up -d --pull never` réutilise les images. Vérifier à nouveau les sondes. Un modèle manquant demandera une connexion. Ne pas compter sur un premier lancement sans Internet.

[Architecture Docker](DOCKER.md) · [Dépannage](TROUBLESHOOTING.md) · [API](API.md)
