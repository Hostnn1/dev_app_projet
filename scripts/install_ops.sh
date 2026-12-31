#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
test -x .venv-ops/bin/python || python3.11 -m venv .venv-ops
source .venv-ops/bin/activate
python -c 'import sys; assert sys.version_info[:2]==(3,11) and sys.prefix!=sys.base_prefix'
python -m pip install -r requirements-ops.txt -r requirements-ops.lock.txt
python -m pip check
MLFLOW_DISABLE_AGENT_HINT=1 MLFLOW_DISABLE_TELEMETRY=true python -c 'import dvc,mlflow,sys;print(sys.version,mlflow.__version__,dvc.__version__)'
