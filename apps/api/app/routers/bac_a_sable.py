"""Instance libre (bac à sable) : un Odoo de démonstration pour s'entraîner sans consigne, sans note ni XP.

Ouverte à tout apprenant connecté, sans prérequis. Elle prend une place de lab comme les autres (file d'attente
comprise) et compte comme le lab en cours de l'apprenant. Elle s'arrête `sandbox_minutes` après être prête, sans
prolongation : rien n'est conservé, chaque lancement repart d'une base neuve. Le suivi, la reprise après une veille
et l'arrêt passent par les routes communes des labs (/labs/sessions/...).
"""

from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import get_db
from app.deps import get_current_user, get_now, get_settings, require_csrf
from app.labs import service
from app.labs.catalog import SANDBOX_ID, LabDefinition
from app.models import LabStatus, User
from app.routers.labs import LabSessionOut, _backend, _promote, _resume, _session_out

router = APIRouter(prefix="/bac-a-sable", tags=["bac-a-sable"])


class SandboxOut(BaseModel):
    titre: str
    description: str
    odoo_version: str
    applications: list[str]
    minutes: int  # durée de vie une fois l'instance prête
    session: LabSessionOut | None  # instance libre en cours de l'apprenant
    autre_lab: str | None  # identifiant d'un autre lab ouvert, qui empêche de lancer l'instance libre


def _sandbox(request: Request) -> LabDefinition:
    sandbox = request.app.state.lab_catalog.get(SANDBOX_ID)
    if sandbox is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "L'instance libre n'est pas disponible sur cette plateforme")
    return sandbox


@router.get("", response_model=SandboxOut)
def read_sandbox(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> SandboxOut:
    sandbox = _sandbox(request)
    backend = _backend(request)
    service.reap(db, backend, settings, now)
    _promote(request, db, settings, now)
    current = service.active_session(db, user.id)
    if current is not None and not service.ensure_alive(db, backend, current):
        current = None
    mine = current if current is not None and current.lab_id == SANDBOX_ID else None
    other = current.lab_id if current is not None and mine is None and current.claimed else None
    return SandboxOut(
        titre=sandbox.titre,
        description=sandbox.ticket.message,
        odoo_version=sandbox.versions[0],
        applications=list(sandbox.objectifs),
        minutes=settings.sandbox_minutes,
        session=_session_out(db, settings, mine) if mine is not None else None,
        autre_lab=other,
    )


@router.post(
    "/sessions",
    response_model=LabSessionOut,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_csrf)],
)
def start_sandbox(
    request: Request,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> LabSessionOut:
    sandbox = _sandbox(request)
    backend = _backend(request)
    service.reap(db, backend, settings, now)
    current = service.active_session(db, user.id)
    if current is not None and current.lab_id == SANDBOX_ID:
        if current.status == LabStatus.SLEEPING:
            return _resume(request, background, db, settings, current, now)  # même instance, même heure de fin
        return _session_out(db, settings, current)  # déjà lancée : on ne la recrée pas
    try:
        session = service.create_session(db, settings, user, sandbox, now, sandbox.versions[0], backend=backend)
    except service.LabAlreadyActiveError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Vous avez déjà un lab en cours : arrêtez-le avant de lancer l'instance libre.",
        ) from exc
    except service.LabCapacityError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Toutes les places sont occupées, réessayez dans quelques minutes."
        ) from exc
    if session.status == LabStatus.STARTING:  # « queued » : la file la démarrera quand une place se libère
        background.add_task(service.run_start, request.app.state.sessionmaker, settings, backend, sandbox, session.id)
    return _session_out(db, settings, session)
