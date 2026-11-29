"""Bloc-notes personnel : notes Markdown privées, exportables."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, get_now, require_csrf
from app.models import Note, User

router = APIRouter(prefix="/notes", tags=["notes"])
MAX_NOTES = 200


class NoteIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    body: str = Field(default="", max_length=20_000)


def _out(note: Note) -> dict:
    return {"id": note.id, "title": note.title, "body": note.body, "updated_at": note.updated_at}


def _own(db: Session, note_id: uuid.UUID, user: User) -> Note:
    note = db.get(Note, note_id)
    if note is None or note.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Note introuvable")
    return note


@router.get("")
def list_notes(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    return [_out(n) for n in db.scalars(select(Note).where(Note.user_id == user.id).order_by(Note.updated_at.desc()))]


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def create_note(
    body: NoteIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    if (db.scalar(select(func.count()).select_from(Note).where(Note.user_id == user.id)) or 0) >= MAX_NOTES:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Limite de {MAX_NOTES} notes atteinte")
    note = Note(user_id=user.id, title=body.title, body=body.body, created_at=now, updated_at=now)
    db.add(note)
    db.commit()
    return _out(note)


@router.put("/{note_id}", dependencies=[Depends(require_csrf)])
def update_note(
    note_id: uuid.UUID,
    body: NoteIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    note = _own(db, note_id, user)
    note.title, note.body, note.updated_at = body.title, body.body, now
    db.commit()
    return _out(note)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)])
def delete_note(note_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    db.delete(_own(db, note_id, user))
    db.commit()
