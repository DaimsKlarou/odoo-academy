"""Cycle de vie des sessions de lab : démarrage, correction, arrêt, nettoyage (docs/infra/serveurs.md, §4)."""

import logging
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.labs import crypto
from app.labs.catalog import LabDefinition
from app.labs.grading import CheckResult, GradingContext, run_checks
from app.labs.odoo_client import OdooClient
from app.models import LabAttempt, LabSession, LabStatus, User

logger = logging.getLogger("academy.labs")

ACTIVE = (LabStatus.STARTING, LabStatus.RUNNING)
SLA_BONUS = 0.15  # docs/produit/mecaniques.md, §4 : +15 % si le ticket est résolu dans le SLA


class LabBackend(Protocol):
    def start(self, lab: LabDefinition, name: str): ...
    def stop(self, name: str) -> None: ...
    def ensure_running(self, name: str) -> bool: ...
    def client(self, name: str, api_key: str) -> OdooClient: ...


class LabCapacityError(Exception):
    pass


class LabAlreadyActiveError(Exception):
    def __init__(self, session: LabSession) -> None:
        self.session = session


def active_session(db: Session, user_id: uuid.UUID) -> LabSession | None:
    return db.scalar(
        select(LabSession)
        .where(LabSession.user_id == user_id, LabSession.status.in_(ACTIVE))
        .order_by(LabSession.created_at.desc())
    )


def create_session(db: Session, settings: Settings, user: User, lab: LabDefinition, now: datetime) -> LabSession:
    """Réserve une session (statut « starting ») ; le démarrage réel se fait en arrière-plan."""
    existing = active_session(db, user.id)
    if existing is not None:
        raise LabAlreadyActiveError(existing)
    active_count = db.scalar(select(func.count()).select_from(LabSession).where(LabSession.status.in_(ACTIVE)))
    if active_count >= settings.labs_max_active:
        raise LabCapacityError()
    session = LabSession(
        user_id=user.id,
        lab_id=lab.id,
        status=LabStatus.STARTING,
        name=f"lab_{secrets.token_hex(5)}",
        created_at=now,
        expires_at=now + timedelta(minutes=settings.labs_ttl_minutes),
        last_activity_at=now,
    )
    db.add(session)
    db.commit()
    return session


def run_start(
    factory: sessionmaker, settings: Settings, backend: LabBackend, lab: LabDefinition, session_id: uuid.UUID
) -> None:
    """Tâche d'arrière-plan : démarre le lab et enregistre son adresse et ses secrets (chiffrés)."""
    with factory() as db:
        session = db.get(LabSession, session_id)
        if session is None or session.status != LabStatus.STARTING:
            return
        try:
            started = backend.start(lab, session.name)
        except Exception:
            logger.exception("Échec du démarrage du lab %s (%s)", lab.id, session.name)
            session.status = LabStatus.FAILED
            session.error = "Le lab n'a pas pu démarrer. Réessayez dans quelques minutes."
            db.commit()
            _safe_stop(backend, session.name)
            return
        session.status = LabStatus.RUNNING
        session.url = started.url
        session.secrets = crypto.encrypt(settings.secret_key, started.secrets)
        db.commit()


def _safe_stop(backend: LabBackend, name: str) -> None:
    try:
        backend.stop(name)
    except Exception:
        logger.exception("Échec de l'arrêt du lab %s", name)


def stop_session(db: Session, backend: LabBackend, session: LabSession) -> None:
    _safe_stop(backend, session.name)
    session.status = LabStatus.STOPPED
    session.secrets = None  # les identifiants d'un lab arrêté ne servent plus
    db.commit()


def check_session(
    db: Session,
    settings: Settings,
    backend: LabBackend,
    lab: LabDefinition,
    session: LabSession,
    user: User,
    now: datetime,
) -> tuple[bool, list[CheckResult], int]:
    """Lance la correction. L'XP n'est attribuée qu'une fois par lab et par apprenant (règle 10)."""
    keys = crypto.decrypt(settings.secret_key, session.secrets).get("api_keys", {})
    admin = backend.client(session.name, keys["__admin__"])
    users = {login: backend.client(session.name, key) for login, key in keys.items() if login != "__admin__"}
    try:
        results = run_checks(lab, GradingContext(admin, users))
    finally:
        for client in (admin, *users.values()):
            client.close()

    passed = all(result.passed for result in results)
    db.add(LabAttempt(session_id=session.id, at=now, passed=passed, results=[r.as_dict() for r in results]))
    session.last_activity_at = now

    awarded = 0
    if passed and session.completed_at is None:
        session.completed_at = now
        already_rewarded = db.scalar(
            select(func.count())
            .select_from(LabSession)
            .where(LabSession.user_id == user.id, LabSession.lab_id == lab.id, LabSession.xp_awarded > 0)
        )
        if not already_rewarded:
            within_sla = now - session.created_at <= timedelta(minutes=lab.ticket.sla_minutes)
            awarded = round(lab.xp * (1 + SLA_BONUS)) if within_sla else lab.xp
            session.xp_awarded = awarded
            user.xp += awarded
    db.commit()
    return passed, results, awarded


def reap(db: Session, backend: LabBackend, settings: Settings, now: datetime) -> int:
    """Arrête les labs expirés (durée de vie) ou inactifs (règle L3). Renvoie le nombre de labs arrêtés."""
    idle_limit = now - timedelta(minutes=settings.labs_idle_minutes)
    stale = db.scalars(
        select(LabSession).where(
            LabSession.status.in_(ACTIVE),
            (LabSession.expires_at <= now) | (LabSession.last_activity_at <= idle_limit),
        )
    ).all()
    for session in stale:
        stop_session(db, backend, session)
    return len(stale)


def ensure_alive(db: Session, backend: LabBackend, session: LabSession) -> bool:
    """Vérifie qu'un lab « running » tourne réellement ; le relance si possible, sinon clôt la session.

    Cas couverts : redémarrage de Docker ou de la VM (conteneur arrêté, routes du proxy perdues).
    """
    if session.status != LabStatus.RUNNING:
        return True
    try:
        alive = backend.ensure_running(session.name)
    except Exception:
        logger.exception("Vérification du lab %s impossible", session.name)
        return True  # Docker momentanément injoignable : on ne clôt pas la session de l'apprenant
    if not alive:
        logger.warning("Lab %s perdu (conteneur ou base disparus) : session close", session.name)
        session.error = "Votre lab s'est arrêté de façon inattendue. Vous pouvez en démarrer un nouveau."
        stop_session(db, backend, session)
    return alive


def reconcile(db: Session, backend: LabBackend) -> int:
    """Au démarrage de l'API : aligne toutes les sessions « running » sur l'état réel de Docker."""
    sessions = db.scalars(select(LabSession).where(LabSession.status == LabStatus.RUNNING)).all()
    return sum(0 if ensure_alive(db, backend, session) else 1 for session in sessions)
