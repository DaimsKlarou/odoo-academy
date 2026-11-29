"""Routes des labs : catalogue, démarrage, correction, arrêt."""

import uuid
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import get_db
from app.deps import get_current_user, get_now, get_settings, require_csrf
from app.labs import crypto, service
from app.labs.catalog import LabDefinition
from app.models import LabAttempt, LabSession, LabStatus, User

router = APIRouter(prefix="/labs", tags=["labs"])


class TicketOut(BaseModel):
    client: str
    commune: str
    interlocuteur: str
    priorite: str
    sla_minutes: int
    message: str


class LabOut(BaseModel):
    id: str
    module: str
    niveau: str
    titre: str
    xp: int
    ticket: TicketOut
    objectifs: list[str]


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
    status: str
    url: str | None
    consultant: ConsultantOut | None
    error: str | None
    created_at: datetime
    expires_at: datetime
    completed_at: datetime | None
    xp_awarded: int
    last_attempt: AttemptOut | None


class CheckResponse(BaseModel):
    passed: bool
    results: list[CheckOut]
    xp_awarded: int


def _catalog(request: Request) -> dict[str, LabDefinition]:
    return request.app.state.lab_catalog


def _backend(request: Request):
    return request.app.state.lab_backend()


def _lab_out(lab: LabDefinition) -> LabOut:
    return LabOut(
        id=lab.id, module=lab.module, niveau=lab.niveau, titre=lab.titre, xp=lab.xp,
        ticket=TicketOut(**lab.ticket.__dict__), objectifs=list(lab.objectifs),
    )  # fmt: skip


def _session_out(db: Session, settings: Settings, session: LabSession) -> LabSessionOut:
    secrets = crypto.decrypt(settings.secret_key, session.secrets)
    attempt = db.scalar(
        select(LabAttempt).where(LabAttempt.session_id == session.id).order_by(LabAttempt.id.desc()).limit(1)
    )
    return LabSessionOut(
        id=session.id,
        lab_id=session.lab_id,
        status=session.status,
        url=session.url if session.status == LabStatus.RUNNING else None,
        consultant=ConsultantOut(**secrets["consultant"]) if "consultant" in secrets else None,
        error=session.error,
        created_at=session.created_at,
        expires_at=session.expires_at,
        completed_at=session.completed_at,
        xp_awarded=session.xp_awarded,
        last_attempt=AttemptOut(at=attempt.at, passed=attempt.passed, results=attempt.results) if attempt else None,
    )


def _own_session(db: Session, session_id: uuid.UUID, user: User) -> LabSession:
    session = db.get(LabSession, session_id)
    # 404 aussi pour la session d'un autre apprenant : on ne révèle pas qu'elle existe (règle 3).
    if session is None or session.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session de lab introuvable")
    return session


@router.get("", response_model=list[LabOut])
def list_labs(
    module: str | None = None,
    _user: User = Depends(get_current_user),
    catalog: dict[str, LabDefinition] = Depends(_catalog),
) -> list[LabOut]:
    return [_lab_out(lab) for lab in catalog.values() if module is None or lab.module == module]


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
) -> LabSessionOut:
    lab = catalog.get(lab_id)
    if lab is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lab introuvable")
    backend = _backend(request)
    service.reap(db, backend, settings, now)
    try:
        session = service.create_session(db, settings, user, lab, now)
    except service.LabAlreadyActiveError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Vous avez déjà un lab en cours : arrêtez-le avant d'en démarrer un autre."
        ) from exc
    except service.LabCapacityError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Tous les labs sont occupés, réessayez dans quelques minutes."
        ) from exc
    background.add_task(service.run_start, request.app.state.sessionmaker, settings, backend, lab, session.id)
    return _session_out(db, settings, session)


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
    session = service.active_session(db, user.id)
    if session is None or not service.ensure_alive(db, backend, session):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucun lab en cours")
    session.last_activity_at = now  # la page du lab ouverte compte comme une activité
    db.commit()
    return _session_out(db, settings, session)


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
    if session.status != LabStatus.RUNNING:
        raise HTTPException(status.HTTP_409_CONFLICT, "Le lab n'est pas démarré")
    backend = _backend(request)
    if not service.ensure_alive(db, backend, session):
        raise HTTPException(status.HTTP_409_CONFLICT, session.error or "Le lab s'est arrêté")
    passed, results, awarded = service.check_session(db, settings, backend, catalog[session.lab_id], session, user, now)
    return CheckResponse(passed=passed, results=[CheckOut(**r.as_dict()) for r in results], xp_awarded=awarded)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)])
def stop_lab(
    session_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    session = _own_session(db, session_id, user)
    if session.status in service.ACTIVE:
        service.stop_session(db, _backend(request), session)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
