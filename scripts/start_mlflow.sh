#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export MLFLOW_DISABLE_AGENT_HINT=1 MLFLOW_DISABLE_TELEMETRY=true DO_NOT_TRACK=1
unset MLFLOW_TRACKING_URI MLFLOW_REGISTRY_URI MLFLOW_DEFAULT_ARTIFACT_ROOT
mkdir -p .ops/artifacts
.venv-ops/bin/python - <<'PY'
import socket
with socket.socket() as s:
    try: s.bind(("127.0.0.1",5001))
    except OSError: raise SystemExit("Port 5001 occupé. Vérifier le serveur existant.")
PY
exec .venv-ops/bin/mlflow server --host 127.0.0.1 --port 5001 --workers 1 \
    --allowed-hosts '127.0.0.1:5001,localhost:5001' \
    --cors-allowed-origins 'http://127.0.0.1:5001' \
    --backend-store-uri sqlite:///.ops/tracking.db --serve-artifacts \
    --artifacts-destination "$PWD/.ops/artifacts"
