#!/bin/bash
# Utilitaires locaux, aucun push par défaut.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export DVC_NO_ANALYTICS=1
DVC=.venv-ops/bin/dvc
STORE="${RECLAML_DVC_STORE:-$HOME/.local/share/reclaml/dvc}"
case "${1:-status}" in
  configure)
    test -d "$STORE" || mkdir -p "$STORE"
    if ! "$DVC" remote list | grep -q '^mac[[:space:]]'; then
      "$DVC" remote add -d --local mac "$STORE"
    fi
    ;;
  status|pull|push) ;;
  *) echo "Utiliser configure, status, pull ou push."; exit 2 ;;
esac
actual=$("$DVC" config remote.mac.url)
if [[ "$actual" != "$STORE" || -L "$STORE" ]]; then echo "Destination locale inattendue"; exit 1; fi
case "${1:-status}" in
  configure) echo "Stockage mac configuré" ;;
  status) "$DVC" status; "$DVC" status -c -r mac ;;
  push) .venv-ops/bin/python scripts/manifest.py; "$DVC" push -r mac ;;
  pull) "$DVC" pull -r mac; .venv-ops/bin/python scripts/manifest.py ;;
esac
