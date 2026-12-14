"""Espace de code des labs : lire, écrire, supprimer des fichiers du module et appliquer les modifications.

Toutes les routes sont réservées au propriétaire de la session (404 sinon, règle 3), exigent un lab démarré et
les écritures exigent le jeton CSRF. Les chemins et contenus sont validés par app/labs/workspace.py avant
d'atteindre Docker. Le contenu des fichiers n'est jamais journalisé : seul l'événement d'audit « lab_apply »
(sans contenu) est enregistré.
"""

import threading
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import audit
from app.db import get_db
from app.deps import get_current_user, get_now, require_csrf
from app.labs import service, workspace
from app.labs.catalog import LabDefinition
from app.models import LabSession, LabStatus, User
from app.routers.labs import _backend, _catalog, _own_session

router = APIRouter(prefix="/labs/sessions/{session_id}/workspace", tags=["labs", "espace de code"])

WRITES_PER_MINUTE = 120
APPLIES_PER_10_MINUTES = 30
APPLY_EVENT = "lab_apply"
_writes: dict[uuid.UUID, deque[datetime]] = defaultdict(deque)
_writes_guard = threading.Lock()


class FileOut(BaseModel):
    path: str
    size: int


class WorkspaceOut(BaseModel):
    modules: list[str]
    default_file: str | None
    files: list[FileOut]
    max_file_kb: int = workspace.MAX_FILE_BYTES // 1024
    max_files: int = workspace.MAX_FILES
    max_total_kb: int = workspace.MAX_TOTAL_BYTES // 1024


class FileContentOut(BaseModel):
    path: str
    content: str


class FileIn(BaseModel):
    path: str = Field(max_length=workspace.MAX_PATH_CHARS + 20)
    content: str = Field(max_length=workspace.MAX_FILE_BYTES * 2)  # le plafond exact (en octets) est vérifié ensuite


class ApplyOut(BaseModel):
    ok: bool
    seconds: float
    summary: str
    output: list[str]


def _open_workspace(
    session_id: uuid.UUID, request: Request, user: User, db: Session, catalog: dict[str, LabDefinition]
) -> tuple[LabSession, LabDefinition, service.LabBackend]:
    """Session du propriétaire, lab à espace de code, démarré et vivant ; renvoie aussi le moteur des labs."""
    session = _own_session(db, session_id, user)
    lab = catalog.get(session.lab_id)
    if lab is None or lab.workspace is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ce lab n'a pas d'espace de code")
    if session.status != LabStatus.RUNNING or not session.claimed:
        raise HTTPException(status.HTTP_409_CONFLICT, "Le lab n'est pas démarré")
    backend = _backend(request)
    if not service.ensure_alive(db, backend, session):
        raise HTTPException(status.HTTP_409_CONFLICT, session.error or "Le lab s'est arrêté")
    return session, lab, backend


def _checked_path(path: str, lab: LabDefinition) -> str:
    try:
        return workspace.validate_path(path, lab.workspace.modules)
    except workspace.WorkspaceError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc


def _touch(db: Session, session: LabSession, now: datetime) -> None:
    """Écrire du code est une activité : sans cela, le lab s'endormirait pendant que l'apprenant tape."""
    session.last_activity_at = now
    db.commit()


def _limit_writes(user: User, now: datetime) -> None:
    with _writes_guard:
        recent = _writes[user.id]
        while recent and now - recent[0] > timedelta(minutes=1):
            recent.popleft()
        if len(recent) >= WRITES_PER_MINUTE:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Trop d'enregistrements : patientez une minute.")
        recent.append(now)


@router.get("", response_model=WorkspaceOut)
def read_workspace(
    session_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    catalog: dict[str, LabDefinition] = Depends(_catalog),
) -> WorkspaceOut:
    session, lab, backend = _open_workspace(session_id, request, user, db, catalog)
    return WorkspaceOut(
        modules=list(lab.workspace.modules),
        default_file=lab.workspace.default_file,
        files=[FileOut(path=f.path, size=f.size) for f in backend.workspace_list(session.name)],
    )


@router.get("/file", response_model=FileContentOut)
def read_file(
    session_id: uuid.UUID,
    path: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    catalog: dict[str, LabDefinition] = Depends(_catalog),
) -> FileContentOut:
    session, lab, backend = _open_workspace(session_id, request, user, db, catalog)
    path = _checked_path(path, lab)
    try:
        data = backend.workspace_read(session.name, path)
        if data is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Fichier introuvable")
        return FileContentOut(path=path, content=workspace.decode_content(data))
    except workspace.WorkspaceError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc


@router.put("/file", response_model=FileOut, dependencies=[Depends(require_csrf)])
def write_file(
    session_id: uuid.UUID,
    body: FileIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    catalog: dict[str, LabDefinition] = Depends(_catalog),
) -> FileOut:
    session, lab, backend = _open_workspace(session_id, request, user, db, catalog)
    path = _checked_path(body.path, lab)
    _limit_writes(user, now)
    try:
        data = workspace.encode_content(body.content)
        existing = {f.path: f.size for f in backend.workspace_list(session.name)}
        workspace.check_quota(existing, path, len(data))
    except workspace.WorkspaceError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    backend.workspace_write(session.name, path, data)
    _touch(db, session, now)
    return FileOut(path=path, size=len(data))


@router.delete("/file", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)])
def delete_file(
    session_id: uuid.UUID,
    path: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    catalog: dict[str, LabDefinition] = Depends(_catalog),
) -> Response:
    session, lab, backend = _open_workspace(session_id, request, user, db, catalog)
    path = _checked_path(path, lab)
    _limit_writes(user, now)
    backend.workspace_delete(session.name, path)
    _touch(db, session, now)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/apply", response_model=ApplyOut, dependencies=[Depends(require_csrf)])
def apply_changes(
    session_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    catalog: dict[str, LabDefinition] = Depends(_catalog),
) -> ApplyOut:
    """Installe ou met à jour le module de l'apprenant puis redémarre Odoo (une application à la fois)."""
    session, lab, backend = _open_workspace(session_id, request, user, db, catalog)
    subject = str(user.id)
    if audit.count_recent(db, APPLY_EVENT, now, timedelta(minutes=10), subject=subject) >= APPLIES_PER_10_MINUTES:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Trop d'applications : patientez quelques minutes.")
    try:
        outcome = backend.workspace_apply(session.name, lab.workspace.modules, session.odoo_version)
    except workspace.WorkspaceBusy as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Une application est déjà en cours sur ce lab.") from exc
    audit.record(
        db, APPLY_EVENT, now, user_id=user.id, subject=subject, ip=audit.client_ip(request),
        detail=f"{lab.id} {'ok' if outcome.ok else 'échec'}",
    )  # fmt: skip
    _touch(db, session, now)
    return ApplyOut(ok=outcome.ok, seconds=outcome.seconds, summary=outcome.summary, output=outcome.output)
