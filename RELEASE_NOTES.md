# ReclaML v1.0.0 — Première version stable

Walid Faddol et Imane Bellghzal · EMSI Casablanca · 2026–2027

Cette version propose une interface en français pour orienter les réclamations en anglais vers huit familles. L’API FastAPI gère les prédictions individuelles ou par lot, les trois meilleurs scores et une alerte sous 60 %. Le modèle de régression logistique utilise 90 000 variables TF-IDF. Sur le test historique déjà consulté, il obtient 84,47 % d’exactitude et 82,05 % de F1 macro. Une validation indépendante reste nécessaire.

## Démarrer depuis les sources du tag

```sh
docker compose -f compose.yaml -f compose.build.yaml build app
docker compose up -d --wait --wait-timeout 120
docker compose exec -T app python probe.py
```

Ouvrir [ReclaML](http://127.0.0.1:8080) et suivre le [guide du professeur](DEMARRAGE_RAPIDE.md) pour copier la clé générée localement. Le paquet inclut la régression logistique et le SGD de repli. La [procédure](docs/DEPLOIEMENT.md) précise les prérequis et les contrôles.

La cible de publication est `ghcr.io/<proprietaire>/reclaml:v1.0.0`. Les images de classification ont été construites et testées en Linux ARM64 natif sur Apple Silicon et en Linux AMD64 par émulation. Le RAG complet a été testé sur ARM64. Aucune exécution sur une machine physique Intel ou AMD n’est attestée. Vérifier le manifeste distant avant d’annoncer la disponibilité du paquet sur chaque plateforme. Le dépôt source permet de construire localement sans accès au registre GHCR de ReclaML.

## Bonus et limites

`docker compose --profile rag --profile ops up -d` ajoute Ollama et MLflow. Le premier téléchargement de BGE-M3 et Qwen2.5 3B demande environ 3,09 Go hors images. La FAQ et les CGV sont fictives. Une source valide ne garantit pas une synthèse exacte. Les 53 runs copiés n’incluent pas le registre PyFunc natif. Les pointeurs DVC et les résultats scientifiques sont distribués, sans corpus ni stockage privé.

Réservé à une démonstration locale. Consulter les conditions des dépendances, les notices tierces et les limites de diffusion avant redistribution.
