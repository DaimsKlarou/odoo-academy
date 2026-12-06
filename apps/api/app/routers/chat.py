"""Discussion communautaire par grade : un espace par grade obtenu, modéré par les mentors et admins."""

import re
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import audit
from app.db import get_db
from app.deps import get_current_user, get_now, require_csrf, require_role
from app.domain.grades import grade_for_level
from app.models import ChatMessage, Role, User
from app.notifications import notify

router = APIRouter(prefix="/chat", tags=["chat"])
MAX_PER_MINUTE = 10
PAGE = 50
# @pseudo : pas collé à un mot, un point ou une arobase (donc pas une adresse e-mail), mêmes caractères que les pseudos.
MENTION = re.compile(r"(?<![\w.@-])@([A-Za-z0-9_.-]{3,24})")
MAX_MENTIONS = 5
EXCERPT = 80
MODERATORS = (Role.MENTOR, Role.FORMATEUR, Role.ADMIN)


class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=1000)


def _check_room(user: User, room: int) -> None:
    # Un apprenant accède aux espaces des grades qu'il a obtenus ; l'équipe pédagogique à tous.
    if room < 0 or (room > user.grade_level and user.role not in {str(r) for r in MODERATORS}):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Espace réservé aux grades supérieurs")


def _author(user: User) -> str:
    return user.pseudo or user.display_name.split(" ")[0]


def _notify_mentions(db: Session, author: User, room: int, text: str, now: datetime) -> None:
    """Prévient (cloche) les personnes citées par @pseudo qui ont accès à cet espace.

    Jamais l'auteur lui-même, jamais un compte désactivé, jamais quelqu'un qui ne pourrait pas lire le message
    (grade insuffisant) : une mention ne doit pas révéler l'existence d'un espace fermé. Au plus 5 personnes
    par message, pour qu'un message ne serve pas à inonder la cloche des autres.
    """
    pseudos: list[str] = []
    for found in MENTION.findall(text):
        pseudo = found.rstrip(".-").lower()  # « @marie. » en fin de phrase : le point n'appartient pas au pseudo
        if len(pseudo) >= 3 and pseudo not in pseudos:
            pseudos.append(pseudo)
    if not pseudos:
        return
    moderators = {str(r) for r in MODERATORS}
    candidates = db.scalars(
        select(User).where(func.lower(User.pseudo).in_(pseudos), User.is_active.is_(True), User.id != author.id)
    ).all()
    payload = {"room": room, "auteur": _author(author), "extrait": text[:EXCERPT]}
    sent = 0
    for target in candidates:
        if target.grade_level < room and target.role not in moderators:
            continue
        if sent >= MAX_MENTIONS:
            break
        notify(db, target.id, "mention", payload, now)
        sent += 1


@router.get("/{room}")
def read_room(
    room: int,
    after: int = 0,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _check_room(user, room)
    moderator = user.role in {str(r) for r in MODERATORS}
    query = select(ChatMessage, User).join(User, User.id == ChatMessage.user_id).where(ChatMessage.room == room)
    if after:
        query = query.where(ChatMessage.id > after)
    if not moderator:
        query = query.where(ChatMessage.hidden.is_(False))
    rows = db.execute(query.order_by(ChatMessage.id.desc()).limit(PAGE)).all()
    return {
        "room": room,
        "titre": grade_for_level(room).title,
        "moderateur": moderator,
        "messages": [
            {
                "id": m.id,
                "auteur": _author(author),
                "moi": author.id == user.id,
                "body": m.body,
                "at": m.created_at,
                "masque": m.hidden,
            }
            for m, author in reversed(rows)
        ],
    }


@router.post("/{room}", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def post_message(
    room: int,
    body: MessageIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    _check_room(user, room)
    if audit.count_recent(db, "chat_post", now, timedelta(minutes=1), subject=str(user.id)) >= MAX_PER_MINUTE:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Doucement : trop de messages en une minute")
    message = ChatMessage(room=room, user_id=user.id, body=body.body.strip(), created_at=now)
    db.add(message)
    _notify_mentions(db, user, room, message.body, now)
    audit.record(db, "chat_post", now, user_id=user.id, subject=str(user.id))
    db.commit()
    return {"id": message.id}


@router.post("/messages/{message_id}/masquer", dependencies=[Depends(require_csrf)])
def hide_message(
    message_id: int,
    moderator: User = Depends(require_role(*MODERATORS)),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    message = db.get(ChatMessage, message_id)
    if message is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message introuvable")
    message.hidden = not message.hidden
    audit.record(
        db, "chat_moderation", now, user_id=moderator.id, detail=f"message {message_id} masqué={message.hidden}"
    )
    db.commit()
    return {"id": message.id, "masque": message.hidden}
