"""Point d'entrée de l'API.

Lancement en développement :
    uv run uvicorn app.main:app --reload
En production (derrière le reverse proxy) :
    uvicorn app.main:app --proxy-headers --forwarded-allow-ips=<ip du proxy> --workers 2
"""

import asyncio
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from functools import cache

from docker.errors import DockerException
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app import rappels
from app.academie import load_courses
from app.aventure import load_towns
from app.config import Settings
from app.db import make_engine, make_sessionmaker
from app.deps import CSRF_HEADER
from app.entretiens import load_interviews
from app.labs import service as lab_service
from app.labs.catalog import SANDBOX_ID, load_adventure_labs, load_catalog, load_sandbox
from app.labs.docker_backend import DockerLabBackend
from app.labs.leader import LeaderLock
from app.routers import (
    academie,
    admin,
    auth,
    avatar,
    aventure,
    bac_a_sable,
    carriere,
    certificats,
    compte,
    connexions,
    entretiens,
    health,
    labs,
    labs_workspace,
    me,
    membres,
    messagerie,
    notes,
    notifications,
    onboarding,
    publications,
)

logger = logging.getLogger("academy")
REMINDER_PERIOD_SECONDS = 300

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
            report = lab_service.capacity_report(db, app.state.settings, app.state.lab_backend())
        if lost:
            logger.warning("%d session(s) de lab perdue(s) close(s) au démarrage", lost)
        if report.get("fits") is False:
            logger.warning(
                "Capacité des labs trop ambitieuse : %d labs x %d Mo + %d Mo d'infrastructure = %d Mo, mais la "
                "machine Docker n'a que %d Mo (labs sûrs : %d). Baissez ACADEMY_LABS_MAX_ACTIVE.",
                report["slots_max"], report["memory_per_lab_mb"], app.state.settings.labs_infra_memory_mb,
                report["required_mb"], report["host_memory_mb"], report["safe_slots"],
            )  # fmt: skip
    except Exception:
        logger.exception("Réconciliation des labs impossible au démarrage (Docker injoignable ?)")


def _labs_maintenance(app: FastAPI, state: lab_service.JanitorState, leader: LeaderLock) -> None:
    """Un passage du nettoyage des labs, dans un seul des workers de l'API."""
    if not leader.acquire():
        return
    try:
        summary = lab_service.maintenance(
            app.state.sessionmaker,
            app.state.settings,
            app.state.lab_backend(),
            app.state.lab_catalog,
            state,
            datetime.now(UTC),
        )
        if any(summary.get(step) for step in ("veille", "arretes", "promus", "orphelins")):
            logger.info("Nettoyage des labs : %s", summary)
    except Exception:
        logger.exception("Nettoyage des labs impossible (Docker injoignable ?)")


async def _labs_janitor_loop(app: FastAPI) -> None:
    """Toutes les minutes : activité, veille, expiration, file d'attente, ressources orphelines."""
    state = lab_service.JanitorState()
    leader = LeaderLock(app.state.engine)
    try:
        while True:
            await asyncio.sleep(app.state.settings.labs_janitor_seconds)
            await run_in_threadpool(_labs_maintenance, app, state, leader)
    finally:
        leader.release()


def _send_reminders(app: FastAPI) -> None:
    try:
        with app.state.sessionmaker() as db:
            sent = rappels.send_daily_reminders(db, app.state.settings, datetime.now(UTC))
            tasks = rappels.send_task_reminders(db, app.state.settings, datetime.now(UTC))
            messages = rappels.send_message_emails(db, app.state.settings, datetime.now(UTC))
        if sent:
            logger.info("%d rappel(s) quotidien(s) envoyé(s)", sent)
        if tasks:
            logger.info("%d rappel(s) de tâche envoyé(s)", tasks)
        if messages:
            logger.info("%d e-mail(s) de messages non lus envoyé(s)", messages)
    except Exception:
        logger.exception("Envoi des rappels quotidiens impossible")


async def _reminders_loop(app: FastAPI) -> None:
    """Toutes les 5 minutes : rappels quotidiens, échéances de tâches et e-mails des messages privés non lus."""
    while True:
        await run_in_threadpool(_send_reminders, app)
        await asyncio.sleep(REMINDER_PERIOD_SECONDS)


@asynccontextmanager
async def _lifespan(app: FastAPI):
    await run_in_threadpool(_reconcile_labs, app)
    background = []
    if app.state.settings.env != "test":
        background = [asyncio.create_task(_reminders_loop(app)), asyncio.create_task(_labs_janitor_loop(app))]
    yield
    for task in background:
        task.cancel()


def create_app(settings: Settings | None = None, engine=None, lab_backend=None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(
        title="Kairos Académie API",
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
    app.state.lab_catalog = {
        **load_catalog(settings.content_dir),
        **load_adventure_labs(settings.content_dir),
    }
    sandbox = load_sandbox(settings.content_dir)
    if sandbox is not None:  # même file, mêmes places et même nettoyage que les labs
        app.state.lab_catalog[SANDBOX_ID] = sandbox
    app.state.courses = load_courses(settings.content_dir)
    app.state.interviews = load_interviews(settings.content_dir)
    app.state.fiches = carriere.load_fiches(settings.content_dir)
    app.state.apercu = academie.load_apercu(settings.content_dir)
    app.state.towns = load_towns(settings.content_dir)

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

    @app.exception_handler(DockerException)
    async def labs_unavailable(request: Request, exc: DockerException) -> JSONResponse:
        # Docker injoignable (VM arrêtée, redémarrage) : le reste de la plateforme continue de fonctionner.
        logger.warning("Service de labs indisponible (%s) path=%s", type(exc).__name__, request.url.path)
        return JSONResponse(
            {"detail": "Le service de labs est momentanément indisponible. Réessayez dans quelques minutes."},
            status_code=503,
            headers={**SECURITY_HEADERS, "Retry-After": "30"},
        )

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
    app.include_router(avatar.router)
    app.include_router(notifications.router)
    app.include_router(admin.router)
    app.include_router(labs.router)
    app.include_router(labs_workspace.router)
    app.include_router(bac_a_sable.router)
    app.include_router(onboarding.router)
    app.include_router(academie.router)
    app.include_router(entretiens.router)
    app.include_router(certificats.router)
    app.include_router(carriere.router)
    app.include_router(notes.router)
    app.include_router(compte.router)
    app.include_router(membres.router)
    app.include_router(connexions.router)
    app.include_router(messagerie.router)
    app.include_router(messagerie.media_router)
    app.include_router(publications.router)
    app.include_router(publications.comment_router)
    app.include_router(aventure.router)
    return app


def __getattr__(name: str):
    # `app` n'est construit qu'à la demande (uvicorn app.main:app) : importer le module, par exemple dans
    # les tests, n'exige pas de configuration.
    if name == "app":
        return create_app()
    raise AttributeError(name)
