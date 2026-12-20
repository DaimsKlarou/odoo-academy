"""Bloc-notes personnel : pages en blocs (éditeur façon Notion), sous-pages, favoris, tâches à échéance.

Une page a un contenu en blocs (`content`, validé par app.notes_content) dont l'API tire l'export Markdown (`body`)
et les tâches (`note_tasks`). Une note envoyée sans `content` (prise de notes du lecteur de cours, anciennes
notes) reste une note Markdown : l'éditeur la convertit en blocs à l'ouverture.
"""

import copy
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, get_now, require_csrf
from app.models import Note, NoteTask, User
from app.notes_content import ContentError, extract_tasks, set_task_checked, to_markdown, validate

router = APIRouter(prefix="/notes", tags=["notes"])
MAX_NOTES = 200
MAX_LEVELS = 3


class NoteIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    body: str = Field(default="", max_length=100_000)
    content: dict | None = None
    icon: str | None = Field(default=None, max_length=16)
    parent_id: uuid.UUID | None = None
    pinned: bool = False
    # Facultatifs : une note prise dans le lecteur de cours garde sa leçon et sa diapo.
    lesson_id: str | None = Field(default=None, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$")
    slide: int | None = Field(default=None, ge=0, le=200)


class TaskDone(BaseModel):
    done: bool


def _summary(note: Note, with_body: bool = False) -> dict:
    data = {
        "id": note.id,
        "title": note.title,
        "icon": note.icon,
        "parent_id": note.parent_id,
        "pinned": note.pinned,
        "lesson_id": note.lesson_id,
        "slide": note.slide,
        "updated_at": note.updated_at,
        "extrait": " ".join(note.body.split())[:160],
        "blocs": note.content is not None,  # page en blocs (sinon note Markdown, convertie par l'éditeur)
    }
    if with_body:
        data["body"] = note.body
    return data


def _full(note: Note) -> dict:
    return {**_summary(note, with_body=True), "content": note.content, "created_at": note.created_at}


def _own(db: Session, note_id: uuid.UUID, user: User) -> Note:
    note = db.get(Note, note_id)
    if note is None or note.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Note introuvable")
    return note


def _check_parent(db: Session, user: User, parent_id: uuid.UUID | None, note_id: uuid.UUID | None = None) -> None:
    """La page parente est à l'utilisateur, n'est pas une sous-page de la page elle-même, trois niveaux au plus."""
    ancestors = 0
    current = parent_id
    while current is not None:
        if current == note_id:
            raise HTTPException(status.HTTP_409_CONFLICT, "Une page ne peut pas aller dans ses propres sous-pages")
        parent = db.get(Note, current)
        if parent is None or parent.user_id != user.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Page parente introuvable")
        ancestors += 1
        if ancestors >= MAX_LEVELS:
            raise HTTPException(status.HTTP_409_CONFLICT, f"{MAX_LEVELS} niveaux de pages au plus")
        current = parent.parent_id


def _apply_content(note: Note, content: dict | None, user: User) -> None:
    if content is None:
        note.content = None
        return
    try:
        validate(content)
    except ContentError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    doc = copy.deepcopy(content)
    extract_tasks(doc)  # pose un identifiant stable sur chaque case à cocher
    note.content = doc
    note.body = to_markdown(doc, user.timezone)


def _sync_tasks(db: Session, note: Note, now: datetime) -> None:
    """Recopie les cases à cocher de la note. Une échéance déjà passée à l'écriture ne déclenche pas de rappel."""
    existing = {t.tid: t for t in db.scalars(select(NoteTask).where(NoteTask.note_id == note.id))}
    found = extract_tasks(note.content) if note.content else []
    for item in found:
        task = existing.pop(item.tid, None)
        if task is None:
            task = NoteTask(note_id=note.id, user_id=note.user_id, tid=item.tid)
            db.add(task)
        if task.due_at != item.due_at:
            task.notified_at = None  # nouvelle échéance : nouveau rappel
        task.text, task.due_at, task.remind, task.done = item.text, item.due_at, item.remind, item.done
        if task.due_at is not None and task.due_at <= now and task.notified_at is None:
            task.notified_at = now
    for stale in existing.values():
        db.delete(stale)


@router.get("")
def list_notes(
    lecon: str | None = Query(default=None, max_length=64),
    q: str | None = Query(default=None, max_length=100),
    complet: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    query = select(Note).where(Note.user_id == user.id)
    if lecon is not None:
        # Notes d'un cours, dans l'ordre des diapos : texte et contenu en blocs, que le panneau du lecteur affiche et
        # modifie avec l'éditeur du bloc-notes.
        rows = db.scalars(query.where(Note.lesson_id == lecon).order_by(Note.slide, Note.created_at))
        return [{**_summary(n, with_body=True), "content": n.content} for n in rows]
    if q:
        pattern = f"%{q.lower()}%"
        query = query.where(or_(func.lower(Note.title).like(pattern), func.lower(Note.body).like(pattern)))
    rows = db.scalars(query.order_by(Note.updated_at.desc()))
    return [_summary(n, with_body=complet) for n in rows]  # complet : export Markdown de tout le bloc-notes


@router.get("/taches")
def list_tasks(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    """Tâches non cochées de toutes les pages : d'abord celles qui ont une échéance, la plus proche en tête."""
    rows = db.execute(
        select(NoteTask, Note.title, Note.icon)
        .join(Note, Note.id == NoteTask.note_id)
        .where(NoteTask.user_id == user.id, NoteTask.done.is_(False))
        .order_by(NoteTask.due_at.is_(None), NoteTask.due_at, NoteTask.id)
        .limit(500)
    )
    return [
        {"id": t.id, "note_id": t.note_id, "note_title": title, "note_icon": icon, "text": t.text, "due_at": t.due_at}
        for t, title, icon in rows
    ]


@router.post("/taches/{task_id}", dependencies=[Depends(require_csrf)])
def check_task(
    task_id: int,
    body: TaskDone,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    task = db.get(NoteTask, task_id)
    if task is None or task.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tâche introuvable")
    note = _own(db, task.note_id, user)
    doc = copy.deepcopy(note.content or {})
    if set_task_checked(doc, task.tid, body.done):
        note.content = doc
        note.body = to_markdown(doc, user.timezone)
        note.updated_at = now
    task.done = body.done
    db.commit()
    return {"id": task.id, "done": task.done}


@router.get("/{note_id}")
def get_note(note_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return _full(_own(db, note_id, user))


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def create_note(
    body: NoteIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    if (db.scalar(select(func.count()).select_from(Note).where(Note.user_id == user.id)) or 0) >= MAX_NOTES:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Limite de {MAX_NOTES} notes atteinte")
    _check_parent(db, user, body.parent_id)
    note = Note(
        user_id=user.id,
        title=body.title,
        body=body.body,
        icon=body.icon,
        parent_id=body.parent_id,
        pinned=body.pinned,
        lesson_id=body.lesson_id,
        slide=body.slide if body.lesson_id else None,
        created_at=now,
        updated_at=now,
    )
    _apply_content(note, body.content, user)
    db.add(note)
    db.flush()
    _sync_tasks(db, note, now)
    db.commit()
    return _full(note)


@router.put("/{note_id}", dependencies=[Depends(require_csrf)])
def update_note(
    note_id: uuid.UUID,
    body: NoteIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    """Mise à jour partielle : seuls les champs envoyés changent. Le rattachement à une leçon reste celui de la
    création. Un texte Markdown envoyé sans `content` (panneau de notes du cours) remplace le contenu en blocs."""
    note = _own(db, note_id, user)
    sent = body.model_fields_set
    note.title = body.title
    if "parent_id" in sent:
        _check_parent(db, user, body.parent_id, note.id)
        note.parent_id = body.parent_id
    if "icon" in sent:
        note.icon = body.icon
    if "pinned" in sent:
        note.pinned = body.pinned
    if "content" in sent:
        _apply_content(note, body.content, user)
        if body.content is None:
            note.body = body.body
    elif "body" in sent:
        note.body, note.content = body.body, None
    note.updated_at = now
    _sync_tasks(db, note, now)
    db.commit()
    return _full(note)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)])
def delete_note(note_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    """Supprime la page et ses sous-pages (avec leurs tâches)."""
    ids = [_own(db, note_id, user).id]
    frontier = list(ids)
    while frontier:
        frontier = list(db.scalars(select(Note.id).where(Note.parent_id.in_(frontier), Note.user_id == user.id)))
        ids.extend(frontier)
    db.execute(delete(NoteTask).where(NoteTask.note_id.in_(ids)))
    for nid in reversed(ids):
        db.execute(delete(Note).where(Note.id == nid))
    db.commit()
