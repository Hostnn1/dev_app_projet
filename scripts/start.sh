#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
umask 077
PY=.venv-api/bin/python
if [[ ! -x "$PY" ]]; then
  python3.14 -m venv .venv-api
fi
if ! "$PY" -c 'import sys,sklearn,fastapi,uvicorn,dotenv,joblib,fastapi_offline; assert sys.version_info[:2]==(3,14) and sklearn.__version__=="1.9.0"' 2>/dev/null; then
  "$PY" -m pip install -r requirements.txt
fi
"$PY" scripts/release_check.py --install
"$PY" scripts/key.py
"$PY" -c 'from src.config import Settings; Settings.load()'
if command -v pbcopy >/dev/null && [[ "${RECLAML_COPY_KEY:-1}" == "1" ]]; then
  "$PY" -c 'from src.config import Settings; print(Settings.load().key,end="")' | pbcopy && echo "Clé copiée. Collez-la dans le champ Clé API avec Cmd+V."
fi
echo "Interface : http://127.0.0.1:8000  •  Swagger : http://127.0.0.1:8000/docs"
exec "$PY" -m uvicorn src.api:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers --no-server-header --log-level critical
