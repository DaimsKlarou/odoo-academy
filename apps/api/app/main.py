"""Point d'entrée de l'API.

Lancement en développement :
    uv run uvicorn app.main:app --reload
En production (derrière le reverse proxy) :
    uvicorn app.main:app --proxy-headers --forwarded-allow-ips=<ip du proxy> --workers 2
"""

import logging
import uuid
from contextlib import asynccontextmanager
from functools import cache

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.academie import load_courses
from app.config import Settings
from app.db import make_engine, make_sessionmaker
from app.deps import CSRF_HEADER
from app.entretiens import load_interviews
from app.labs import service as lab_service
from app.labs.catalog import load_catalog
from app.labs.docker_backend import DockerLabBackend
from app.routers import (
    academie,
    admin,
    auth,
    carriere,
    certificats,
    chat,
    compte,
    entretiens,
    health,
    labs,
    me,
    notes,
    onboarding,
)

logger = logging.getLogger("academy")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
    "Cache-Control": "no-store",
}

# La page /docs (Swagger UI, hors production uniquement) charge ses fichiers depuis un CDN et un script en ligne.
DOCS_CSP = (
    "default-src 'none'; script-src https://cdn.jsdelivr.net 'unsafe-inline'; "
    "style-src https://cdn.jsdelivr.net; img-src https://fastapi.tiangolo.com data:; "
    "connect-src 'self'; frame-ancestors 'none'"
)


def _reconcile_labs(app: FastAPI) -> None:
    """Après un redémarrage (API, Docker ou VM) : relance les labs encore utiles, clôt les labs perdus."""
    try:
        with app.state.sessionmaker() as db:
            lost = lab_service.reconcile(db, app.state.lab_backend())
        if lost:
            logger.warning("%d session(s) de lab perdue(s) close(s) au démarrage", lost)
    except Exception:
        logger.exception("Réconciliation des labs impossible au démarrage (Docker injoignable ?)")


@asynccontextmanager
async def _lifespan(app: FastAPI):
    await run_in_threadpool(_reconcile_labs, app)
    yield


def create_app(settings: Settings | None = None, engine=None, lab_backend=None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(
        title="Odoo Academy API",
        version="0.1.0",
        lifespan=_lifespan,
        debug=False,  # jamais de trace renvoyée au client (règle 20)
        # Documentation interactive seulement hors production.
        openapi_url=None if settings.is_production else "/openapi.json",
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
    )
    app.state.settings = settings
    app.state.engine = engine or make_engine(settings.database_url)
    app.state.sessionmaker = make_sessionmaker(app.state.engine)
    app.state.lab_catalog = load_catalog(settings.content_dir)
    app.state.courses = load_courses(settings.content_dir)
    app.state.interviews = load_interviews(settings.content_dir)
    app.state.fiches = carriere.load_fiches(settings.content_dir)

    @cache
    def _lab_backend():
        # Créé au premier usage : l'API démarre même si Docker n'est pas disponible.
        return lab_backend or DockerLabBackend(settings)

    app.state.lab_backend = _lab_backend

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        request.state.request_id = uuid.uuid4().hex
        response = await call_next(request)
        if not settings.is_production and request.url.path == "/docs":
            response.headers["Content-Security-Policy"] = DOCS_CSP
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(Exception)
    async def unhandled_error(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", uuid.uuid4().hex)
        logger.exception("Erreur non gérée request_id=%s path=%s", request_id, request.url.path)
        return JSONResponse(
            {"detail": "Erreur interne. Communiquez cet identifiant au support.", "request_id": request_id},
            status_code=500,
            headers={**SECURITY_HEADERS, "X-Request-ID": request_id},
        )

    # Ajouté en dernier : le middleware CORS enveloppe tous les autres (règle 17).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", CSRF_HEADER],
        max_age=600,
    )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(me.router)
    app.include_router(admin.router)
    app.include_router(labs.router)
    app.include_router(onboarding.router)
    app.include_router(academie.router)
    app.include_router(entretiens.router)
    app.include_router(certificats.router)
    app.include_router(carriere.router)
    app.include_router(notes.router)
    app.include_router(compte.router)
    app.include_router(chat.router)
    return app


def __getattr__(name: str):
    # `app` n'est construit qu'à la demande (uvicorn app.main:app) : importer le module, par exemple dans
    # les tests, n'exige pas de configuration.
    if name == "app":
        return create_app()
    raise AttributeError(name)
