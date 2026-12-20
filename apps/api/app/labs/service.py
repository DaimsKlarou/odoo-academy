"""Cycle de vie des sessions de lab : démarrage, correction, arrêt, nettoyage (docs/infra/serveurs.md, §4)."""

import logging
import secrets
import threading
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Protocol

import httpx
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker

from app import aventure as adventure_module
from app.config import Settings
from app.labs import crypto
from app.labs.catalog import SANDBOX_ID, LabDefinition
from app.labs.grading import CheckResult, GradingContext, WorkspaceFiles, run_checks
from app.labs.odoo_client import OdooClient
from app.labs.workspace import ApplyOutcome, WorkspaceFile
from app.models import AdventureProgress, LabAttempt, LabSession, LabStatus, User

logger = logging.getLogger("academy.labs")

# Places occupées : ces sessions consomment de la mémoire sur le serveur (c'est ce que plafonne labs_max_active).
SLOT_STATES = (LabStatus.STARTING, LabStatus.RUNNING)
# Lab « en cours » d'un apprenant : il n'en a qu'un à la fois, qu'il attende, démarre, travaille ou dorme.
ACTIVE = (LabStatus.QUEUED, LabStatus.STARTING, LabStatus.RUNNING, LabStatus.SLEEPING)
SLA_BONUS = 0.15  # docs/produit/mecaniques.md, §4 : +15 % si le ticket est résolu dans le SLA


def utcnow() -> datetime:
    """Horloge des tâches d'arrière-plan (les routes utilisent get_now ; les tests remplacent les deux)."""
    return datetime.now(UTC)


class LabBackend(Protocol):
    def start(self, lab: LabDefinition, name: str, version: str, on_phase=None, lang: str = "fr_FR"): ...
    def stop(self, name: str) -> None: ...
    def ensure_running(self, name: str) -> bool: ...
    def hibernate(self, name: str) -> None: ...
    def has_http_activity(self, name: str, since: float) -> bool: ...
    def list_lab_containers(self) -> set[str]: ...
    def list_lab_resources(self) -> set[str]: ...
    def client(
        self, name: str, api_key: str, version: str = "19", login: str = "consultant", lang: str | None = None
    ) -> OdooClient: ...
    # Espace de code (labs dont lab.yaml a un bloc `workspace:`).
    def workspace_list(self, name: str) -> list[WorkspaceFile]: ...
    def workspace_read(self, name: str, path: str) -> bytes | None: ...
    def workspace_write(self, name: str, path: str, data: bytes) -> None: ...
    def workspace_delete(self, name: str, path: str) -> bool: ...
    def workspace_apply(self, name: str, modules: tuple[str, ...], version: str) -> ApplyOutcome: ...
    def http(self, name: str) -> httpx.Client: ...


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
    """Un lab préparé jamais ouvert, un lab déjà réussi ou un lab en veille peut laisser sa place à un autre."""
    return not session.claimed or session.completed_at is not None or session.status == LabStatus.SLEEPING


def slots_used(db: Session) -> int:
    """Labs qui occupent de la mémoire (en démarrage ou en marche) : ce que plafonne labs_max_active."""
    return db.scalar(select(func.count()).select_from(LabSession).where(LabSession.status.in_(SLOT_STATES))) or 0


def starting_count(db: Session) -> int:
    """Labs en cours de démarrage : chacun consomme ~1 CPU pendant ~30 s."""
    return db.scalar(select(func.count()).select_from(LabSession).where(LabSession.status == LabStatus.STARTING)) or 0


def queue_length(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(LabSession).where(LabSession.status == LabStatus.QUEUED)) or 0


def queue_position(db: Session, session: LabSession) -> int:
    """Rang dans la file d'attente : 1 = prochain à démarrer."""
    ahead = db.scalar(
        select(func.count())
        .select_from(LabSession)
        .where(LabSession.status == LabStatus.QUEUED, LabSession.created_at < session.created_at)
    )
    return (ahead or 0) + 1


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
    """Réserve une session : « starting » s'il y a de la place, sinon « queued » (file d'attente).

    Le démarrage réel se fait en arrière-plan. Un préchargement (claimed=False) ne fait jamais la queue, et la
    file a une taille maximale : au-delà, la plateforme répond « saturée ».
    """
    existing = active_session(db, user.id)
    if existing is not None:
        # Un simple préchargement (claimed=False) ne détruit jamais un lab en veille : seul un démarrage voulu le fait.
        sleeping_kept = existing.status == LabStatus.SLEEPING and not claimed
        if backend is None or not _releasable(existing) or sleeping_kept:
            raise LabAlreadyActiveError(existing)
        stop_session(db, backend, existing)  # lab préparé, réussi ou en veille : il laisse sa place
    # File d'attente si la mémoire est pleine, ou si trop de démarrages sont déjà en cours (protège le processeur).
    queued = slots_used(db) >= settings.labs_max_active or starting_count(db) >= settings.labs_max_parallel_starts
    if queued and (not claimed or queue_length(db) >= settings.labs_queue_max):
        raise LabCapacityError()
    lifetime = settings.labs_queue_timeout_minutes if queued else settings.labs_ttl_minutes
    session = LabSession(
        user_id=user.id,
        lab_id=lab.id,
        odoo_version=version,
        status=LabStatus.QUEUED if queued else LabStatus.STARTING,
        claimed=claimed,
        name=f"lab_{secrets.token_hex(5)}",
        created_at=now,
        expires_at=now + timedelta(minutes=lifetime),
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

        owner = db.get(User, session.user_id)
        lang = owner.lab_lang if owner is not None else "fr_FR"  # réglage « Langue d'Odoo dans les labs »
        try:
            started = backend.start(lab, session.name, session.odoo_version, on_phase=on_phase, lang=lang)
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
        if session.lab_id == SANDBOX_ID:
            # Instance libre : durée fixe à partir du moment où elle est prête, jamais prolongée ensuite.
            session.expires_at = utcnow() + timedelta(minutes=settings.sandbox_minutes)
        db.commit()


def _safe_stop(backend: LabBackend, name: str) -> None:
    try:
        backend.stop(name)
    except Exception:
        logger.exception("Échec de l'arrêt du lab %s", name)


def stop_session(db: Session, backend: LabBackend, session: LabSession) -> None:
    # Une session en file n'a encore aucune ressource, sauf un lab en veille qui attend une place pour reprendre.
    if session.status != LabStatus.QUEUED or session.secrets is not None:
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
    session_secrets = crypto.decrypt(settings.secret_key, session.secrets)
    keys = session_secrets.get("api_keys", {})
    version = session.odoo_version
    # Langue de démarrage de l'instance : le correcteur lit ce que l'apprenant a saisi dans cette langue. Les sessions
    # ouvertes avant la traduction des labs n'en ont pas : lecture dans la langue de chaque utilisateur, comme avant.
    lang = session_secrets.get("lang")
    admin = backend.client(session.name, keys["__admin__"], version, lang=lang)
    users = {
        login: backend.client(session.name, key, version, login, lang=lang)
        for login, key in keys.items()
        if login != "__admin__"
    }
    files = WorkspaceFiles(backend, session.name) if lab.workspace is not None else None
    http = backend.http(session.name) if lab.workspace is not None else None
    try:
        results = run_checks(lab, GradingContext(admin, users, files=files, http=http), version)
    finally:
        for client in (admin, *users.values(), *([http] if http is not None else [])):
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
    """Libère les labs expirés, inactifs (règle L3), préparés jamais ouverts, perdus au démarrage ou trop attendus."""
    idle_limit = now - timedelta(minutes=settings.labs_idle_minutes)
    prepared_limit = now - timedelta(minutes=settings.labs_prepared_minutes)
    start_limit = now - timedelta(minutes=settings.labs_start_timeout_minutes)
    stale = db.scalars(
        select(LabSession).where(
            LabSession.status.in_(ACTIVE),
            (LabSession.expires_at <= now)
            | ((LabSession.status != LabStatus.QUEUED) & (LabSession.last_activity_at <= idle_limit))
            | (LabSession.claimed.is_(False) & (LabSession.created_at <= prepared_limit))
            | ((LabSession.status == LabStatus.STARTING) & (LabSession.created_at <= start_limit)),
        )
    ).all()
    for session in stale:
        was_queued = session.status == LabStatus.QUEUED and session.secrets is None
        lost_start = session.status == LabStatus.STARTING and session.created_at <= start_limit
        stop_session(db, backend, session)
        if was_queued:
            session.error = "Aucune place ne s'est libérée à temps. Réessayez dans quelques minutes."
        elif lost_start:
            session.status = LabStatus.FAILED
            session.error = "Le lab n'a pas pu démarrer. Réessayez dans quelques minutes."
        db.commit()
    return len(stale)


# --- Veille, reprise, file d'attente ------------------------------------------------------------------------------


def hibernate_idle(db: Session, backend: LabBackend, settings: Settings, now: datetime) -> int:
    """Met en veille les labs sans trafic : conteneur arrêté (mémoire libérée), base conservée pour reprendre."""
    limit = now - timedelta(minutes=settings.labs_hibernate_minutes)
    idle = db.scalars(
        select(LabSession).where(
            LabSession.status == LabStatus.RUNNING, LabSession.claimed.is_(True), LabSession.last_activity_at <= limit
        )
    ).all()
    done = 0
    for session in idle:
        try:
            backend.hibernate(session.name)
        except Exception:
            logger.exception("Mise en veille impossible pour le lab %s", session.name)
            continue
        session.status = LabStatus.SLEEPING
        session.phase = "veille"
        done += 1
    db.commit()
    return done


def resume_session(db: Session, settings: Settings, session: LabSession, now: datetime) -> LabSession:
    """L'apprenant reprend un lab en veille : redémarrage s'il y a de la place, sinon il entre dans la file."""
    session.last_activity_at = now
    session.phase = "reprise"
    if slots_used(db) >= settings.labs_max_active:
        session.status = LabStatus.QUEUED
        if session.lab_id != SANDBOX_ID:  # l'instance libre garde son heure de fin : l'attente compte dedans
            session.expires_at = min(session.expires_at, now + timedelta(minutes=settings.labs_queue_timeout_minutes))
    else:
        session.status = LabStatus.STARTING
    db.commit()
    return session


def run_resume(factory: sessionmaker, settings: Settings, backend: LabBackend, session_id: uuid.UUID) -> None:
    """Tâche d'arrière-plan : redémarre le conteneur d'un lab en veille (la base n'a pas bougé)."""
    with factory() as db:
        taken = db.execute(
            update(LabSession)
            .where(LabSession.id == session_id, LabSession.status == LabStatus.STARTING, LabSession.phase == "reprise")
            .values(phase="demarrage")
        )
        db.commit()
        if taken.rowcount != 1:
            return
        session = db.get(LabSession, session_id)
        try:
            alive = backend.ensure_running(session.name)
        except Exception:
            logger.exception("Reprise impossible du lab %s", session.name)
            alive = False
        db.refresh(session)
        if session.status != LabStatus.STARTING:
            return  # arrêté par l'apprenant pendant la reprise
        if alive:
            session.status = LabStatus.RUNNING
            session.phase = "pret"
            db.commit()
        else:
            session.error = "Votre lab n'a pas pu reprendre. Vous pouvez en démarrer un nouveau."
            stop_session(db, backend, session)


def _spawn(fn, *args) -> None:
    threading.Thread(target=fn, args=args, daemon=True, name="labs-start").start()


def promote_queue(
    db: Session,
    factory: sessionmaker,
    settings: Settings,
    backend: LabBackend,
    catalog: dict[str, LabDefinition],
    now: datetime,
    spawn=None,
) -> int:
    """Fait entrer dans la plateforme les apprenants en attente, dans l'ordre d'arrivée.

    Deux plafonds : les places libres, et les démarrages simultanés (chaque démarrage consomme ~1 CPU pendant
    ~30 s : mille démarrages d'un coup saturent le serveur même s'il a la mémoire).
    """
    spawn = spawn or _spawn  # résolu à l'appel : les tests le remplacent par une exécution synchrone
    free = min(settings.labs_max_active - slots_used(db), settings.labs_max_parallel_starts - starting_count(db))
    if free <= 0:
        return 0
    waiting = db.scalars(
        select(LabSession).where(LabSession.status == LabStatus.QUEUED).order_by(LabSession.created_at).limit(free)
    ).all()
    jobs: list[tuple[bool, LabDefinition | None, uuid.UUID]] = []
    for session in waiting:
        resuming = session.secrets is not None  # un lab en veille a déjà ses identifiants
        lab = catalog.get(session.lab_id)
        if not resuming and lab is None:
            session.status, session.error = LabStatus.FAILED, "Ce lab n'est plus disponible."
            continue
        session.status = LabStatus.STARTING
        session.phase = "reprise" if resuming else None
        session.last_activity_at = now
        if not (resuming and session.lab_id == SANDBOX_ID):  # instance libre reprise : jamais prolongée
            session.expires_at = now + timedelta(minutes=settings.labs_ttl_minutes)
        if not resuming:
            session.created_at = now  # le chronomètre du SLA démarre avec le lab, pas dans la file
        jobs.append((resuming, lab, session.id))
    db.commit()
    for resuming, lab, session_id in jobs:
        if resuming:
            spawn(run_resume, factory, settings, backend, session_id)
        else:
            spawn(run_start, factory, settings, backend, lab, session_id)
    return len(jobs)


# --- Nettoyage automatique -----------------------------------------------------------------------------------------


@dataclass
class JanitorState:
    """Mémoire du nettoyage automatique (un seul processus l'exécute à la fois : voir app/labs/leader.py)."""

    last_scan: datetime | None = None
    orphans_seen: dict[str, datetime] = field(default_factory=dict)


def refresh_activity(db: Session, backend: LabBackend, state: JanitorState, now: datetime) -> int:
    """Marque comme actifs les labs qui ont reçu des requêtes depuis le dernier passage.

    Le signal vient du journal d'Odoo, pas de la page de la plateforme : un onglet laissé ouvert ne maintient
    plus un lab en vie, et un lab ouvert dans un autre onglet n'est pas arrêté pendant qu'on y travaille.
    """
    since = (state.last_scan or now - timedelta(minutes=2)).timestamp()
    active = 0
    for session in db.scalars(select(LabSession).where(LabSession.status == LabStatus.RUNNING)).all():
        try:
            if backend.has_http_activity(session.name, since):
                session.last_activity_at = now
                active += 1
        except Exception:
            logger.exception("Lecture de l'activité impossible pour le lab %s", session.name)
    db.commit()
    state.last_scan = now
    return active


def sweep_orphans(
    db: Session, backend: LabBackend, settings: Settings, state: JanitorState, now: datetime
) -> list[str]:
    """Supprime les conteneurs, bases et rôles de labs qui n'appartiennent à aucune session en cours.

    Une ressource n'est supprimée qu'après `labs_orphan_grace_minutes` d'orphelinat constaté : un démarrage en
    cours ou un script de preuve (qui n'enregistre pas de session) a le temps de se terminer.
    """
    known = set(db.scalars(select(LabSession.name).where(LabSession.status.in_(ACTIVE))).all())
    orphans = (backend.list_lab_containers() | backend.list_lab_resources()) - known
    for name in set(state.orphans_seen) - orphans:
        del state.orphans_seen[name]  # la ressource a disparu ou est redevenue légitime
    grace = timedelta(minutes=settings.labs_orphan_grace_minutes)
    removed: list[str] = []
    for name in sorted(orphans):
        if now - state.orphans_seen.setdefault(name, now) >= grace:
            _safe_stop(backend, name)
            state.orphans_seen.pop(name, None)
            removed.append(name)
    if removed:
        logger.warning("Ressources de lab orphelines supprimées : %s", ", ".join(removed))
    return removed


def capacity_report(db: Session, settings: Settings, backend: LabBackend | None = None) -> dict:
    """État de la capacité : places, file, veille, et adéquation avec la mémoire de la machine Docker."""
    counts = {str(k): v for k, v in db.execute(
        select(LabSession.status, func.count()).where(LabSession.status.in_(ACTIVE)).group_by(LabSession.status)
    ).all()}  # fmt: skip
    report = {
        "running": counts.get("running", 0),
        "starting": counts.get("starting", 0),
        "sleeping": counts.get("sleeping", 0),
        "queued": counts.get("queued", 0),
        "slots_max": settings.labs_max_active,
        "memory_per_lab_mb": settings.labs_memory_mb,
        "required_mb": settings.labs_max_active * settings.labs_memory_mb + settings.labs_infra_memory_mb,
    }
    report["slots_used"] = report["running"] + report["starting"]
    if backend is not None:
        try:
            host = backend.host_memory_mb()
        except Exception:
            host = None
        report["host_memory_mb"] = host
        if host is not None:
            report["fits"] = report["required_mb"] <= host
            report["safe_slots"] = max(0, (host - settings.labs_infra_memory_mb) // settings.labs_memory_mb)
    return report


def maintenance(
    factory: sessionmaker,
    settings: Settings,
    backend: LabBackend,
    catalog: dict[str, LabDefinition],
    state: JanitorState,
    now: datetime,
    spawn=None,
) -> dict[str, int]:
    """Un passage du nettoyage automatique : activité, veille, expiration, file d'attente, orphelins.

    L'ordre compte : l'activité est relevée d'abord (un lab utilisé ne dort ni n'expire), la veille et les
    expirations libèrent des places, puis la file d'attente les attribue.
    """
    steps = [
        ("actifs", lambda db: refresh_activity(db, backend, state, now)),
        ("veille", lambda db: hibernate_idle(db, backend, settings, now)),
        ("arretes", lambda db: reap(db, backend, settings, now)),
        ("promus", lambda db: promote_queue(db, factory, settings, backend, catalog, now, spawn)),
        ("orphelins", lambda db: len(sweep_orphans(db, backend, settings, state, now))),
    ]
    summary: dict[str, int] = {}
    for label, step in steps:
        try:
            with factory() as db:
                summary[label] = step(db)
        except Exception:
            logger.exception("Nettoyage des labs : étape « %s » en échec", label)
    return summary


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
