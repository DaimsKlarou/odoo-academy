"""Cycle de vie des sessions de lab : démarrage, correction, arrêt, nettoyage (docs/infra/serveurs.md, §4)."""

import logging
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Protocol

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker

from app import aventure as adventure_module
from app.config import Settings
from app.labs import crypto
from app.labs.catalog import LabDefinition
from app.labs.grading import CheckResult, GradingContext, run_checks
from app.labs.odoo_client import OdooClient
from app.models import AdventureProgress, LabAttempt, LabSession, LabStatus, User

logger = logging.getLogger("academy.labs")

ACTIVE = (LabStatus.STARTING, LabStatus.RUNNING)
SLA_BONUS = 0.15  # docs/produit/mecaniques.md, §4 : +15 % si le ticket est résolu dans le SLA


class LabBackend(Protocol):
    def start(self, lab: LabDefinition, name: str, version: str, on_phase=None): ...
    def stop(self, name: str) -> None: ...
    def ensure_running(self, name: str) -> bool: ...
    def client(self, name: str, api_key: str, version: str = "19", login: str = "consultant") -> OdooClient: ...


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


def _releasable(session: LabSession) -> bool:
    """Un lab préparé jamais ouvert, ou un lab déjà réussi, peut laisser sa place à un autre."""
    return not session.claimed or session.completed_at is not None


def create_session(
    db: Session,
    settings: Settings,
    user: User,
    lab: LabDefinition,
    now: datetime,
    version: str = "19",
    claimed: bool = True,
    backend: LabBackend | None = None,
) -> LabSession:
    """Réserve une session (statut « starting ») ; le démarrage réel se fait en arrière-plan."""
    existing = active_session(db, user.id)
    if existing is not None:
        if backend is None or not _releasable(existing):
            raise LabAlreadyActiveError(existing)
        stop_session(db, backend, existing)  # lab préparé ou réussi : il laisse sa place
    active_count = db.scalar(select(func.count()).select_from(LabSession).where(LabSession.status.in_(ACTIVE)))
    if active_count >= settings.labs_max_active:
        raise LabCapacityError()
    session = LabSession(
        user_id=user.id,
        lab_id=lab.id,
        odoo_version=version,
        status=LabStatus.STARTING,
        claimed=claimed,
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
        # Prise en charge exclusive : si deux préparations se croisent, une seule tâche démarre le lab.
        taken = db.execute(
            update(LabSession)
            .where(LabSession.id == session_id, LabSession.status == LabStatus.STARTING, LabSession.phase.is_(None))
            .values(phase="file")
        )
        db.commit()
        if taken.rowcount != 1:
            return
        session = db.get(LabSession, session_id)
        session_id_value = session.id

        def on_phase(phase: str) -> None:
            # Session courte et dédiée : l'étape est visible immédiatement par l'apprenant (sondage du front).
            with factory() as progress:
                progress.execute(update(LabSession).where(LabSession.id == session_id_value).values(phase=phase))
                progress.commit()

        try:
            started = backend.start(lab, session.name, session.odoo_version, on_phase=on_phase)
        except Exception:
            logger.exception("Échec du démarrage du lab %s (%s)", lab.id, session.name)
            session.status = LabStatus.FAILED
            session.error = "Le lab n'a pas pu démarrer. Réessayez dans quelques minutes."
            db.commit()
            _safe_stop(backend, session.name)
            return
        db.refresh(session)
        session.status = LabStatus.RUNNING
        session.phase = "pret"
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
    version = session.odoo_version
    admin = backend.client(session.name, keys["__admin__"], version)
    users = {
        login: backend.client(session.name, key, version, login) for login, key in keys.items() if login != "__admin__"
    }
    try:
        results = run_checks(lab, GradingContext(admin, users), version)
    finally:
        for client in (admin, *users.values()):
            client.close()

    if lab.kind == "aventure":
        return _score_adventure(db, lab, session, user, results, now)

    passed = all(result.passed for result in results)
    db.add(LabAttempt(session_id=session.id, at=now, passed=passed, results=[r.as_dict() for r in results]))
    session.last_activity_at = now

    awarded = 0
    if passed and session.completed_at is None:
        session.completed_at = now
        already_rewarded = db.scalar(
            select(func.count())
            .select_from(LabSession)
            .where(
                LabSession.user_id == user.id,
                LabSession.lab_id == lab.id,
                LabSession.odoo_version == session.odoo_version,  # XP gagnée une fois par lab ET par version
                LabSession.xp_awarded > 0,
            )
        )
        if not already_rewarded:
            within_sla = now - session.created_at <= timedelta(minutes=lab.ticket.sla_minutes)
            awarded = round(lab.xp * (1 + SLA_BONUS)) if within_sla else lab.xp
            session.xp_awarded = awarded
            user.xp += awarded
    db.commit()
    return passed, results, awarded


def _score_adventure(
    db: Session,
    lab: LabDefinition,
    session: LabSession,
    user: User,
    results: list[CheckResult],
    now: datetime,
) -> tuple[bool, list[CheckResult], int]:
    """Correction d'un défi d'aventure : score selon les problèmes corrigés et le temps écoulé depuis l'ouverture."""
    adventure = lab.aventure
    problems, guards = adventure_module.split_results(results)
    fixed = sum(1 for r in problems if r.passed)
    collateral = any(not g.passed for g in guards)
    seconds = max(0.0, (now - session.created_at).total_seconds())  # created_at est remis à l'ouverture du lab
    row = db.get(AdventureProgress, (user.id, lab.id, session.odoo_version)) or AdventureProgress(
        user_id=user.id, code=lab.id, odoo_version=session.odoo_version
    )
    row.attempts = (row.attempts or 0) + 1
    score = adventure_module.compute_score(
        adventure.points, fixed, adventure.problemes, seconds, adventure.temps_reference_minutes,
        row.hints_used or 0, collateral,
    )  # fmt: skip
    row.last_score, row.last_fixed = score, fixed
    awarded = 0
    if score > (row.best_score or 0):
        # L'XP suit le meilleur score : seul le gain par rapport au record précédent est accordé.
        awarded = score - (row.best_score or 0)
        row.best_score, row.best_fixed, row.best_seconds = score, fixed, round(seconds)
        row.xp_awarded = (row.xp_awarded or 0) + awarded
        user.xp += awarded
    passed = fixed == adventure.problemes and not collateral
    if passed and session.completed_at is None:
        session.completed_at = now
        if row.solved_at is None:
            row.solved_at = now
    db.add(row)
    shown = adventure_module.present_results(adventure.detail, results)
    db.add(LabAttempt(session_id=session.id, at=now, passed=passed, results=[r.as_dict() for r in shown]))
    session.last_activity_at = now
    db.commit()
    return passed, shown, awarded


def reap(db: Session, backend: LabBackend, settings: Settings, now: datetime) -> int:
    """Arrête les labs expirés, inactifs (règle L3) ou préparés mais jamais ouverts."""
    idle_limit = now - timedelta(minutes=settings.labs_idle_minutes)
    prepared_limit = now - timedelta(minutes=settings.labs_prepared_minutes)
    stale = db.scalars(
        select(LabSession).where(
            LabSession.status.in_(ACTIVE),
            (LabSession.expires_at <= now)
            | (LabSession.last_activity_at <= idle_limit)
            | (LabSession.claimed.is_(False) & (LabSession.created_at <= prepared_limit)),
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


def prepare_session(
    db: Session, settings: Settings, backend: LabBackend, user: User, lab: LabDefinition, now: datetime, version: str
) -> LabSession | None:
    """Prépare le lab en arrière-plan pendant que l'apprenant lit le ticket (sans le lui attribuer).

    Renvoie la session préparée (nouvelle ou existante), ou None si l'apprenant a déjà un autre lab ouvert en
    cours ou si la capacité est atteinte : la préparation est un bonus, jamais un blocage.
    """
    existing = active_session(db, user.id)
    if existing is not None and existing.lab_id == lab.id and existing.odoo_version == version:
        return existing
    try:
        return create_session(db, settings, user, lab, now, version, claimed=False, backend=backend)
    except (LabAlreadyActiveError, LabCapacityError):
        return None


def claim_session(db: Session, settings: Settings, session: LabSession, now: datetime) -> LabSession:
    """L'apprenant ouvre le lab préparé : le chronomètre du SLA et la durée de vie démarrent maintenant."""
    session.claimed = True
    session.created_at = now
    session.expires_at = now + timedelta(minutes=settings.labs_ttl_minutes)
    session.last_activity_at = now
    db.commit()
    return session
