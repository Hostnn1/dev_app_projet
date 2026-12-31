"""Déclarations communes aux routes v1 et à leurs deux alias historiques."""

import json
from fastapi.responses import StreamingResponse
from time import perf_counter

from fastapi import APIRouter, HTTPException, Request
from src import rag
from src.auth import protect
from src.config import LEGACY_TEXT, MAX_BATCH, MAX_BODY
from src.errors import ERRORS
from src.ml_service import CATEGORIES
from src import schemas as s

HEALTH = "Santé et disponibilité"
ML = "Machine Learning"
ONE = "Classification individuelle"
MANY = "Classification par lot"
ASK = "Assistant documentaire"
TAGS = [HEALTH, ML, ONE, MANY, ASK]


def service(request):
    classifier = request.app.state.classifier
    if classifier is None:
        raise HTTPException(503)
    return classifier


def elapsed(request, start):
    return dict(
        request_id=request.state.request_id,
        processing_ms=round((perf_counter() - start) * 1000, 3),
    )


def documented(*codes):
    return {
        code: dict(
            model=s.Error,
            description=ERRORS[code][1],
            **(
                {
                    "headers": {
                        "Retry-After": {
                            "schema": {"type": "integer"},
                            "description": "Secondes à attendre.",
                        }
                    }
                }
                if code == 429
                else {}
            ),
        )
        for code in codes
    }


def router(settings):
    r = APIRouter(
        responses={
            200: {
                "description": "Traitement réussi.",
                "headers": {
                    "X-Request-ID": {
                        "description": "Identifiant unique de la requête.",
                        "schema": {"type": "string"},
                    }
                },
            },
            **documented(400, 403, 404, 405, 413, 500),
        }
    )
    complaint = s.complaint(settings.max_text)
    legacy = s.complaint(LEGACY_TEXT, "LegacyComplaint")
    batch = s.batch(settings.max_text)
    post = documented(401, 415, 422, 429, 503)
    ask_responses = {
        **post,
        200: {
            **r.responses[200],
            "content": {
                "application/x-ndjson": {
                    "schema": {
                        "type": "string",
                        "description": "Une ligne JSON par événement. La dernière porte la réponse sous data.",
                    }
                }
            },
        },
    }
    info = documented(401, 429, 503)

    @r.get(
        "/health",
        response_model=s.Health,
        tags=[HEALTH],
        summary="Vérifier le processus HTTP",
    )
    async def health(request: Request):
        engine = request.app.state.classifier
        return dict(status="ok", version=engine.meta.version if engine else None)

    @r.get(
        "/ready",
        response_model=s.Health,
        tags=[HEALTH],
        responses=documented(503),
        summary="Vérifier la disponibilité du classifieur",
    )
    async def ready(request: Request):
        return dict(status="ready", version=service(request).meta.version)

    @r.get(
        "/api/v1/model/info",
        response_model=s.ModelInfo,
        tags=[ML],
        dependencies=protect("info"),
        responses=info,
        summary="Identifier le modèle actif",
    )
    async def model_info(request: Request):
        """Les performances historiques portent sur un test déjà consulté. Aucun chemin local n’est exposé."""
        meta = service(request).meta
        return dict(
            model=settings.model,
            algorithm=meta.classifier.__name__,
            version=meta.version,
            features=meta.features,
            ngram_range=(1, meta.order),
            language="en",
            threshold=settings.threshold,
            historical_accuracy=meta.accuracy,
            historical_f1_macro=meta.f1_macro,
            max_text=settings.max_text,
            max_batch=MAX_BATCH,
            max_body_bytes=MAX_BODY,
        )

    @r.get(
        "/api/v1/categories",
        response_model=list[s.Category],
        tags=[ML],
        dependencies=protect("info"),
        responses=documented(401, 429),
        summary="Décrire les huit familles de produits",
    )
    async def categories():
        return [dict(name=k, description=v) for k, v in CATEGORIES.items()]

    @r.post(
        "/api/v1/predict",
        response_model=s.Prediction,
        tags=[ONE],
        dependencies=protect("predict"),
        responses=post,
        summary="Classer une réclamation en anglais",
    )
    def predict(request: Request, item: complaint):
        """Renvoie les trois familles les mieux notées. Un score individuel reste indicatif."""
        start = perf_counter()
        result = service(request).predict([item.text], settings.threshold)[0]
        return dict(**result, **elapsed(request, start))

    @r.post(
        "/predict",
        response_model=s.Prediction,
        tags=[ONE],
        deprecated=True,
        dependencies=protect("predict"),
        responses=post,
        summary="Ancien format individuel",
    )
    def old_predict(request: Request, item: legacy):
        """Compatibilité avec l’interface initiale. Utiliser /api/v1/predict pour les nouveaux clients."""
        return predict(request, item)

    @r.post(
        "/api/v1/predict/batch",
        response_model=s.Predictions,
        tags=[MANY],
        dependencies=protect("batch"),
        responses=post,
        summary="Classer un lot de récits en anglais",
    )
    def predict_batch(request: Request, item: batch):
        """Une seule vectorisation pour le lot. Un récit inutilisable invalide le lot entier. Ordre préservé."""
        start = perf_counter()
        engine = service(request)
        results = engine.predict(item.texts, settings.threshold)
        return dict(
            results=results, version=engine.meta.version, **elapsed(request, start)
        )

    @r.get(
        "/api/v1/assistant/status",
        response_model=s.AssistantStatus,
        tags=[ASK],
        dependencies=protect("info"),
        responses=documented(401, 429),
        summary="Vérifier les modèles documentaires locaux",
    )
    def assistant_status():
        """État du registre Ollama. Cette sonde ne lance aucune génération."""
        return rag.status(settings.rag)

    @r.post(
        "/ask",
        response_model=s.Answer,
        tags=[ASK],
        deprecated=True,
        dependencies=protect("ask"),
        responses=ask_responses,
        summary="Ancien accès documentaire",
    )
    @r.post(
        "/api/v1/ask",
        response_model=s.Answer,
        tags=[ASK],
        dependencies=protect("ask"),
        responses=ask_responses,
        summary="Interroger la FAQ et les CGV fictives",
    )
    def ask(request: Request, item: s.Question):
        """Question autonome en français. Réponse générée, extrait ou abstention.
        JSON par défaut. Avec Accept: application/x-ndjson, événements search,
        generation si nécessaire et result contenant la réponse validée sous data.
        Les scores de recherche ne garantissent pas l’exactitude de la réponse."""

        start = perf_counter()
        if request.headers.get("accept") == "application/x-ndjson":

            def stream():
                for stage, data in rag.events(item.question, settings.rag):
                    event = {"stage": stage}
                    if stage == "result":
                        event["data"] = s.Answer(
                            **data, **elapsed(request, start)
                        ).model_dump()
                    yield json.dumps(event, ensure_ascii=False) + "\n"

            return StreamingResponse(stream(), media_type="application/x-ndjson")
        return dict(
            **rag.answer(item.question, settings.rag), **elapsed(request, start)
        )

    return r
