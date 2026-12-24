"""Routes des labs : catalogue, démarrage, correction, arrêt."""

import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import aventure as adventure
from app.academie import Courses
from app.config import Settings
from app.db import get_db
from app.deps import get_current_user, get_now, get_settings, require_csrf
from app.domain import deblocage
from app.domain.parcours import LATEST_VERSION
from app.labs import crypto, service
from app.labs.catalog import SANDBOX_ID, LabDefinition
from app.models import AdventureProgress, LabAttempt, LabSession, LabStatus, LearnerProfile, User
from app.progression import notify_if_grade_ready

router = APIRouter(prefix="/labs", tags=["labs"])


class TicketOut(BaseModel):
    client: str
    commune: str
    interlocuteur: str
    priorite: str
    sla_minutes: int
    message: str


class AdventureOut(BaseModel):
    ville: int
    points: int
    temps_reference_minutes: int
    detail: int
    problemes: int
    nb_indices: int


class WorkspaceInfoOut(BaseModel):
    """Le lab demande d'écrire un module : l'éditeur de code est proposé (routes de labs_workspace.py)."""

    modules: list[str]
    default_file: str | None = None


class LabOut(BaseModel):
    id: str
    module: str
    niveau: str
    titre: str
    xp: int
    ticket: TicketOut
    objectifs: list[str]
    versions: list[str]
    kind: str = "lab"
    aventure: AdventureOut | None = None
    workspace: WorkspaceInfoOut | None = None


class ConsultantOut(BaseModel):
    login: str
    password: str


class CheckOut(BaseModel):
    code: str
    label: str
    passed: bool
    detail: str


class AttemptOut(BaseModel):
    at: datetime
    passed: bool
    results: list[CheckOut]


class LabSessionOut(BaseModel):
    id: uuid.UUID
    lab_id: str
    odoo_version: str
    status: str
    phase: str | None
    claimed: bool
    url: str | None
    consultant: ConsultantOut | None
    error: str | None
    created_at: datetime
    expires_at: datetime
    completed_at: datetime | None
    xp_awarded: int
    last_attempt: AttemptOut | None
    # File d'attente (status « queued ») : rang (1 = prochain) et nombre de personnes en attente.
    queue_position: int | None = None
    queue_size: int | None = None
    # Date à laquelle le lab sera supprimé faute d'activité (status « running » ou « sleeping »).
    idle_deadline: datetime | None = None


class CheckResponse(BaseModel):
    passed: bool
    results: list[CheckOut]
    xp_awarded: int
    # Défis d'aventure : score de cette vérification, record, problèmes corrigés
    score: int | None = None
    meilleur: int | None = None
    corriges: int | None = None
    problemes: int | None = None


def _check_adventure_unlocked(request: Request, db: Session, user: User, lab: LabDefinition, version: str) -> None:
    """Un défi d'aventure n'est ouvert qu'une fois l'étape précédente validée par son correcteur automatique."""
    if lab.kind != "aventure":
        return
    state = request.app.state
    solved = adventure.solved_towns(db, user, version, state.lab_catalog)
    if not adventure.is_unlocked(state.towns, lab.aventure.ville, solved):
        raise HTTPException(status.HTTP_403_FORBIDDEN, adventure.LOCKED_MESSAGE)


def _catalog(request: Request) -> dict[str, LabDefinition]:
    return request.app.state.lab_catalog


def _courses(request: Request) -> Courses:
    return request.app.state.courses


def _check_course_done(db: Session, user: User, courses: Courses, lab: LabDefinition, version: str) -> None:
    """Un lab n'est accessible qu'une fois le cours de son module terminé ou son test de niveau réussi."""
    if not deblocage.lab_unlocked(db, user.id, version, courses, lab):
        raise HTTPException(status.HTTP_403_FORBIDDEN, deblocage.LOCKED_MESSAGE)


def _backend(request: Request):
    return request.app.state.lab_backend()


def _lab_out(lab: LabDefinition) -> LabOut:
    return LabOut(
        id=lab.id, module=lab.module, niveau=lab.niveau, titre=lab.titre, xp=lab.xp,
        ticket=TicketOut(**lab.ticket.__dict__), objectifs=list(lab.objectifs), versions=list(lab.versions),
        kind=lab.kind,
        aventure=(
            AdventureOut(
                ville=lab.aventure.ville, points=lab.aventure.points,
                temps_reference_minutes=lab.aventure.temps_reference_minutes, detail=lab.aventure.detail,
                problemes=lab.aventure.problemes, nb_indices=len(lab.aventure.indices),
            )
            if lab.aventure
            else None
        ),
        workspace=(
            WorkspaceInfoOut(modules=list(lab.workspace.modules), default_file=lab.workspace.default_file)
            if lab.workspace
            else None
        ),
    )  # fmt: skip


def user_version(db: Session, user: User) -> str:
    """Version d'Odoo choisie dans le questionnaire d'orientation (la plus récente à défaut)."""
    profile = db.get(LearnerProfile, user.id)
    return profile.odoo_version if profile else LATEST_VERSION


def _session_out(db: Session, settings: Settings, session: LabSession) -> LabSessionOut:
    secrets = crypto.decrypt(settings.secret_key, session.secrets)
    attempt = db.scalar(
        select(LabAttempt).where(LabAttempt.session_id == session.id).order_by(LabAttempt.id.desc()).limit(1)
    )
    return LabSessionOut(
        id=session.id,
        lab_id=session.lab_id,
        odoo_version=session.odoo_version,
        status=session.status,
        phase=session.phase,
        claimed=session.claimed,
        url=session.url if session.status == LabStatus.RUNNING else None,
        consultant=ConsultantOut(**secrets["consultant"]) if "consultant" in secrets else None,
        error=session.error,
        created_at=session.created_at,
        expires_at=session.expires_at,
        completed_at=session.completed_at,
        xp_awarded=session.xp_awarded,
        last_attempt=AttemptOut(at=attempt.at, passed=attempt.passed, results=attempt.results) if attempt else None,
        queue_position=service.queue_position(db, session) if session.status == LabStatus.QUEUED else None,
        queue_size=service.queue_length(db) if session.status == LabStatus.QUEUED else None,
        idle_deadline=(
            session.last_activity_at + timedelta(minutes=settings.labs_idle_minutes)
            if session.status in (LabStatus.RUNNING, LabStatus.SLEEPING)
            else None
        ),
    )


def _promote(request: Request, db: Session, settings: Settings, now: datetime) -> None:
    """Attribue les places libérées aux apprenants en file : la file avance dès qu'un lab s'arrête."""
    service.promote_queue(
        db, request.app.state.sessionmaker, settings, _backend(request), request.app.state.lab_catalog, now
    )


def _resume(
    request: Request, background: BackgroundTasks, db: Session, settings: Settings, session: LabSession, now: datetime
) -> LabSessionOut:
    """Reprise d'un lab en veille : redémarrage immédiat s'il y a de la place, sinon mise en file."""
    session = service.resume_session(db, settings, session, now)
    if session.status == LabStatus.STARTING:
        background.add_task(service.run_resume, request.app.state.sessionmaker, settings, _backend(request), session.id)
    return _session_out(db, settings, session)


def _own_session(db: Session, session_id: uuid.UUID, user: User) -> LabSession:
    session = db.get(LabSession, session_id)
    # 404 aussi pour la session d'un autre apprenant : on ne révèle pas qu'elle existe (règle 3).
    if session is None or session.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session de lab introuvable")
    return session


@router.get("", response_model=list[LabOut])
def list_labs(
    module: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    catalog: dict[str, LabDefinition] = Depends(_catalog),
    courses: Courses = Depends(_courses),
) -> list[LabOut]:
    """Labs débloqués de la version d'Odoo de l'apprenant (cours terminé ou test de niveau réussi)."""
    version = user_version(db, user)
    validated = deblocage.validated_lessons(db, user.id, version)
    return [
        _lab_out(lab)
        for lab in catalog.values()
        if lab.kind == "lab"
        and version in lab.versions
        and deblocage.is_unlocked(lab, courses, validated)
        and (module is None or lab.module == module)
    ]


@router.get("/{lab_id}", response_model=LabOut)
def read_lab(
    lab_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    catalog: dict[str, LabDefinition] = Depends(_catalog),
    courses: Courses = Depends(_courses),
) -> LabOut:
    """Un lab ou un défi d'aventure (le poste de travail les affiche de la même façon)."""
    lab = catalog.get(lab_id)
    version = user_version(db, user)
    if lab is None or lab.kind == SANDBOX_ID or version not in lab.versions:  # instance libre : /bac-a-sable
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lab introuvable pour votre version d'Odoo")
    _check_course_done(db, user, courses, lab, version)
    return _lab_out(lab)


@router.post(
    "/{lab_id}/sessions",
    response_model=LabSessionOut,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_csrf)],
)
def start_lab(
    lab_id: str,
    request: Request,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
    catalog: dict[str, LabDefinition] = Depends(_catalog),
    courses: Courses = Depends(_courses),
) -> LabSessionOut:
    lab = catalog.get(lab_id)
    version = user_version(db, user)
    if lab is None or lab.kind == SANDBOX_ID or version not in lab.versions:  # instance libre : /bac-a-sable
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Lab introuvable en Odoo {version}")
    _check_adventure_unlocked(request, db, user, lab, version)
    _check_course_done(db, user, courses, lab, version)
    backend = _backend(request)
    service.reap(db, backend, settings, now)
    prepared = service.active_session(db, user.id)
    if prepared is not None and not prepared.claimed and prepared.lab_id == lab.id and prepared.odoo_version == version:
        # Le lab a été préparé pendant la lecture du ticket : accès immédiat (ou presque).
        return _session_out(db, settings, service.claim_session(db, settings, prepared, now))
    if (
        prepared is not None
        and prepared.status == LabStatus.SLEEPING
        and prepared.lab_id == lab.id
        and prepared.odoo_version == version
    ):
        return _resume(request, background, db, settings, prepared, now)  # « Démarrer » reprend le lab en veille
    try:
        session = service.create_session(db, settings, user, lab, now, version, backend=backend)
    except service.LabAlreadyActiveError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Vous avez déjà un lab en cours : arrêtez-le avant d'en démarrer un autre."
        ) from exc
    except service.LabCapacityError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Tous les labs sont occupés, réessayez dans quelques minutes."
        ) from exc
    if session.status == LabStatus.STARTING:  # « queued » : la file démarrera le lab quand une place se libère
        background.add_task(service.run_start, request.app.state.sessionmaker, settings, backend, lab, session.id)
    return _session_out(db, settings, session)


@router.post("/{lab_id}/prepare", dependencies=[Depends(require_csrf)])
def prepare_lab(
    lab_id: str,
    request: Request,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
    catalog: dict[str, LabDefinition] = Depends(_catalog),
    courses: Courses = Depends(_courses),
) -> Response:
    """Préchargement : appelé quand l'apprenant ouvre la page d'un lab, pendant qu'il lit le ticket.

    Renvoie 202 et la session préparée, ou 204 si rien n'est préparé (autre lab ouvert, capacité atteinte).
    """
    lab = catalog.get(lab_id)
    version = user_version(db, user)
    if lab is None or lab.kind == SANDBOX_ID or version not in lab.versions:  # instance libre : /bac-a-sable
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Lab introuvable en Odoo {version}")
    _check_adventure_unlocked(request, db, user, lab, version)
    _check_course_done(db, user, courses, lab, version)
    backend = _backend(request)
    service.reap(db, backend, settings, now)
    session = service.prepare_session(db, settings, backend, user, lab, now, version)
    if session is None:
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    if session.status == LabStatus.STARTING:  # run_start ignore une session déjà prise en charge
        background.add_task(service.run_start, request.app.state.sessionmaker, settings, backend, lab, session.id)
    body = _session_out(db, settings, session).model_dump_json()
    return Response(body, status_code=status.HTTP_202_ACCEPTED, media_type="application/json")


@router.get("/sessions/current", response_model=LabSessionOut)
def current_session(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> LabSessionOut:
    backend = _backend(request)
    service.reap(db, backend, settings, now)
    _promote(request, db, settings, now)
    session = service.active_session(db, user.id)
    if session is None or not service.ensure_alive(db, backend, session):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucun lab en cours")
    # Consulter la page ne compte pas comme une activité : seul le trafic réel d'Odoo, une correction ou une
    # reprise maintiennent le lab en vie (sinon un onglet oublié garderait un lab pendant des heures).
    return _session_out(db, settings, session)


@router.post("/sessions/{session_id}/resume", response_model=LabSessionOut, dependencies=[Depends(require_csrf)])
def resume_lab(
    session_id: uuid.UUID,
    request: Request,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> LabSessionOut:
    """Reprend un lab mis en veille (conteneur arrêté pour libérer la mémoire, base conservée)."""
    session = _own_session(db, session_id, user)
    if session.status != LabStatus.SLEEPING:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ce lab n'est pas en veille")
    return _resume(request, background, db, settings, session, now)


@router.post("/sessions/{session_id}/check", response_model=CheckResponse, dependencies=[Depends(require_csrf)])
def check_lab(
    session_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
    catalog: dict[str, LabDefinition] = Depends(_catalog),
) -> CheckResponse:
    session = _own_session(db, session_id, user)
    if session.lab_id == SANDBOX_ID:
        raise HTTPException(status.HTTP_409_CONFLICT, "L'instance libre n'est pas notée : il n'y a rien à vérifier.")
    if session.status != LabStatus.RUNNING:
        raise HTTPException(status.HTTP_409_CONFLICT, "Le lab n'est pas démarré")
    backend = _backend(request)
    if not service.ensure_alive(db, backend, session):
        raise HTTPException(status.HTTP_409_CONFLICT, session.error or "Le lab s'est arrêté")
    passed, results, awarded = service.check_session(db, settings, backend, catalog[session.lab_id], session, user, now)
    if awarded:
        state = request.app.state
        notify_if_grade_ready(db, user, session.odoo_version, state.interviews, state.courses, now)
        db.commit()
    response = CheckResponse(passed=passed, results=[CheckOut(**r.as_dict()) for r in results], xp_awarded=awarded)
    lab = catalog[session.lab_id]
    if lab.kind == "aventure":
        row = db.get(AdventureProgress, (user.id, lab.id, session.odoo_version))
        response.score, response.meilleur = row.last_score, row.best_score
        response.corriges, response.problemes = row.last_fixed, lab.aventure.problemes
    return response


@router.get("/sessions/{session_id}/logs")
def lab_logs(
    session_id: uuid.UUID,
    request: Request,
    lines: int = 200,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Journal du serveur Odoo du lab, affiché dans le terminal du poste de travail."""
    session = _own_session(db, session_id, user)
    if session.status != LabStatus.RUNNING:
        return {"lines": []}
    return {"lines": _backend(request).logs(session.name, max(1, min(lines, 500)))}


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)])
def stop_lab(
    session_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> Response:
    session = _own_session(db, session_id, user)
    if session.status in service.ACTIVE:
        service.stop_session(db, _backend(request), session)
        _promote(request, db, settings, now)  # la place libérée va tout de suite au premier de la file
    return Response(status_code=status.HTTP_204_NO_CONTENT)
