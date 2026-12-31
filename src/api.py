"""Point d'entrée historique : uvicorn src.api:app."""

from contextlib import asynccontextmanager
from importlib.util import find_spec
from pathlib import Path

from fastapi import FastAPI
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.auth import Limiter
from src.config import MAX_BATCH, MAX_BODY, ROOT, Settings
from src.errors import install_handlers
from src.middleware import HTTPGuard
from src.ml_service import CATEGORIES, REGISTRY, Classifier
from src.routes import TAGS, router

TITLE = "ReclaML — API de classification intelligente des réclamations clients"


@asynccontextmanager
async def lifespan(app):
    # Pas de bascule silencieuse en cas d'artefact corrompu.
    try:
        app.state.classifier = Classifier(REGISTRY[app.state.settings.model])
    except Exception:
        app.state.classifier = None
    try:
        yield
    finally:
        app.state.classifier = None


def create_app(settings=None):
    cfg = settings or Settings.load()
    description = f"""**EMSI Casablanca · Sujet 5** — Orienter un récit financier anglais vers le bon service.
Les huit familles sont {", ".join(CATEGORIES)}.

Le modèle TF-IDF est conçu pour des récits anglais. La langue n'est pas détectée automatiquement.
L’assistant interroge une FAQ et des conditions fictives en français.

Dans **Authorize**, coller uniquement la clé locale. Les routes métier exigent **X-API-Key**.
Les sondes de santé et la documentation sont publiques. N’envoyez aucune donnée personnelle.

- JSON UTF-8, corps limité à {MAX_BODY} octets. Un lot contient 1 à {MAX_BATCH} récits.
- Sur 60 secondes glissantes, {cfg.predict_rpm} classements individuels, {cfg.batch_rpm} lots,
  {cfg.ask_rpm} questions et {cfg.info_rpm} consultations de métadonnées. Les alias partagent les quotas.
- Les scores sont indicatifs. Sous {cfg.threshold * 100:g} %, une relecture humaine est recommandée.
  Les familles rares et les récits ambigus peuvent être mal orientés.
- Chaque réponse comporte X-Request-ID. Une erreur contient code, message, detail et request_id.
  En cas de 429, respecter Retry-After en secondes.
"""
    app = FastAPI(
        title=TITLE,
        version="1.1.0",
        description=description,
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
        redirect_slashes=False,
        openapi_tags=[{"name": t} for t in TAGS],
    )
    app.state.settings = cfg
    app.state.classifier = None
    app.state.limiter = Limiter(cfg.quotas)
    app.add_middleware(HTTPGuard)
    install_handlers(app)
    app.include_router(router(cfg))
    app.mount("/assets", StaticFiles(directory=ROOT / "web"), name="assets")
    spec = find_spec("fastapi_offline")
    if spec:
        app.mount(
            "/documentation-assets",
            StaticFiles(directory=Path(spec.origin).parent / "static"),
            name="doc-assets",
        )

    @app.get("/", include_in_schema=False)
    async def ui():
        return FileResponse(ROOT / "web/index.html")

    @app.get("/docs", include_in_schema=False)
    async def swagger():
        return get_swagger_ui_html(
            openapi_url="/openapi.json",
            title="Swagger · ReclaML",
            swagger_js_url="/documentation-assets/swagger-ui-bundle.js",
            swagger_css_url="/documentation-assets/swagger-ui.css",
            swagger_favicon_url="/documentation-assets/favicon.png",
            swagger_ui_parameters={
                "persistAuthorization": False,
                "validatorUrl": None,
                "showCommonExtensions": False,
            },
        )

    @app.get("/redoc", include_in_schema=False)
    async def redoc():
        return get_redoc_html(
            openapi_url="/openapi.json",
            title="ReDoc · ReclaML",
            redoc_js_url="/documentation-assets/redoc.standalone.js",
            redoc_favicon_url="/documentation-assets/favicon.png",
            with_google_fonts=False,
        )

    return app


app = create_app()
