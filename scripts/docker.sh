#!/usr/bin/env bash
# Le nom de projet, les ports et le choix de l’image suivent Compose.
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose version >/dev/null
case "${DOCKER_HOST:-$(docker context inspect --format '{{.Endpoints.docker.Host}}')}" in
 unix://*) ;;
 *) echo "Choisir un moteur Docker local." >&2; exit 1 ;;
esac
docker info >/dev/null 2>&1 || { echo "Démarrer Docker." >&2; exit 1; }
compose=(docker compose)
all=(docker compose --profile '*')
case "${1:-start}" in
 build)
   bash scripts/docker_models.sh
   docker compose -f compose.yaml -f compose.build.yaml build app
   exit ;;
 key)
   secret=(docker compose exec -T app cat /run/secrets/api_key)
   if command -v pbcopy >/dev/null; then "${secret[@]}" | pbcopy
   elif command -v wl-copy >/dev/null; then "${secret[@]}" | wl-copy
   elif command -v xclip >/dev/null; then "${secret[@]}" | xclip -selection clipboard
   else echo "Voir DEMARRAGE_RAPIDE.md pour le presse-papiers." >&2; exit 2; fi
   echo "Clé copiée, coller dans le champ masqué." ; exit ;;
 verify) docker compose exec -T app python probe.py "${2:-}"; exit ;;
 status) "${all[@]}" ps -a; exit ;;
 logs) docker compose logs --tail 25 app; exit ;;
 stop|down) "${all[@]}" "$1"; exit ;;
 start) ;;
 rag) compose+=(--profile rag) ;;
 demo) compose+=(--profile rag --profile ops) ;;
 tracking) compose+=(--profile ops) ;;
 offline) compose+=(--profile rag); export COMPOSE_PROFILES=rag ;;
 *) echo 'Choisir build, start, rag, demo, tracking, verify, key, status, logs, offline, stop ou down.' >&2; exit 2 ;;
esac
if [[ ${1:-} == offline ]]; then
 docker compose --profile rag run --rm --no-deps -T verify-weights
 "${compose[@]}" up -d --pull never
else
 "${compose[@]}" up -d
fi
echo "Application sur http://$(docker compose port ingress 8080) après passage à healthy. Swagger sous /docs."
