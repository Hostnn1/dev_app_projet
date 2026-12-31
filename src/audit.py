"""Une ligne JSON par réponse, sur stdout uniquement."""

from datetime import datetime, timezone
import json
import logging
import sys

logger = logging.getLogger("reclaml.http")
logger.propagate = False
logger.setLevel(logging.INFO)
if not logger.handlers:
    logger.addHandler(logging.StreamHandler(sys.stdout))


def log_response(scope, status, duration, version):
    state = scope["state"]
    route = getattr(scope.get("route"), "path", None)
    if not route:
        # Les URLs inconnues, chemins de fichiers et paramètres ne sont jamais copiés.
        path = scope.get("path", "")
        if path.startswith(("/assets/", "/documentation-assets/")):
            route = "/assets/{fichier}"
        elif path in {
            "/openapi.json",
            "/api/v1/predict",
            "/api/v1/ask",
            "/api/v1/predict/batch",
            "/predict",
            "/ask",
        }:
            route = path
    method = scope.get("method")
    event = dict(
        timestamp=datetime.now(timezone.utc).isoformat(),
        request_id=state["request_id"],
        method=method
        if method in {"GET", "POST", "HEAD", "PUT", "PATCH", "DELETE", "OPTIONS"}
        else "OTHER",
        route=route or "/<non-resolue>",
        status=status,
        duration_ms=round(duration * 1000, 3),
        version=version,
        error=state.get("error"),
    )
    logger.info(json.dumps(event, ensure_ascii=False, separators=(",", ":")))
