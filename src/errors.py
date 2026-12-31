"""Erreurs filtrées. Aucun message d'exception ou contenu client dans la réponse."""

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from src.ml_service import UnusableText
from src.schemas import Error

ERRORS = {
    400: ("bad_request", "Requête ou JSON incorrect."),
    401: ("unauthorized", "Clé absente ou invalide."),
    403: ("forbidden", "Origine ou hôte non autorisé."),
    404: ("not_found", "Ressource introuvable."),
    405: ("method_not_allowed", "Méthode non autorisée."),
    413: ("body_too_large", "Corps de requête trop volumineux."),
    415: ("unsupported_media", "Un document application/json en UTF-8 est requis."),
    422: ("invalid_input", "Format ou longueur invalide. Consultez /docs."),
    429: ("rate_limited", "Trop de requêtes. Réessayez après le délai indiqué."),
    500: ("internal_error", "Erreur interne du service."),
    503: ("not_ready", "Modèle indisponible."),
}


def failure(scope, status, headers=None, reason=None):
    code, message = reason or ERRORS.get(status, ERRORS[500])
    scope["state"]["error"] = code
    safe = {k: v for k, v in (headers or {}).items() if k.lower() in ("allow", "retry-after")}
    if status == 401:
        safe["WWW-Authenticate"] = "APIKey"
    body = Error(
        code=code, message=message, detail=message, request_id=scope["state"]["request_id"]
    )
    return JSONResponse(body.model_dump(), status_code=status, headers=safe)


def install_handlers(app):
    @app.exception_handler(HTTPException)
    async def http(request, exc):
        return failure(request.scope, exc.status_code, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation(request, exc):
        malformed = any(e["type"] == "json_invalid" for e in exc.errors())
        return failure(request.scope, 400 if malformed else 422)

    @app.exception_handler(UnusableText)
    async def unusable(request, exc):
        return failure(
            request.scope,
            422,
            reason=("unusable_text", "Ajoutez des précisions en anglais à chaque récit."),
        )
