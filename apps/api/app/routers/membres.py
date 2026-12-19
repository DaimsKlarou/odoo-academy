"""Profils publics des membres : recherche par pseudo, profil (avatar, grade, bio, vitrine, publications), avatar.

Réservé aux membres connectés à la plateforme ; seuls les comptes qui ont choisi un pseudo sont visibles.
Un blocage, dans un sens ou dans l'autre, rend le profil introuvable (404).
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import communaute as com
from app.academie import Courses
from app.db import get_db
from app.deps import get_current_user, get_now, require_csrf
from app.models import Conversation, Post, User, UserAvatar
from app.routers.avatar import avatar_response
from app.routers.carriere import _courses, points, showcase_of

router = APIRouter(prefix="/membres", tags=["communauté"])
SEARCH_LIMIT = 20


class ReportIn(BaseModel):
    motif: str = Field(min_length=3, max_length=280)


def relation(db: Session, me: User, other: User) -> dict:
    """Où en sont deux personnes : moi, aucune, envoyee, recue (avec l'id de la demande), connecte."""
    if me.id == other.id:
        return {"etat": "moi"}
    link = com.connection_between(db, me.id, other.id)
    if link is None or link.status == "refusee":
        return {"etat": "aucune"}
    if link.status == "acceptee":
        pair = ":".join(sorted((str(me.id), str(other.id))))
        conv = db.scalar(select(Conversation.id).where(Conversation.pair_key == pair))
        return {"etat": "connecte", "conversation_id": conv}
    if link.requester_id == me.id:
        return {"etat": "envoyee", "demande_id": link.id}
    return {"etat": "recue", "demande_id": link.id}


def _visible(db: Session, me: User, pseudo: str) -> User:
    other = com.find_member(db, pseudo)
    if other is None or (other.id != me.id and com.is_blocked(db, me.id, other.id)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Membre introuvable")
    return other


@router.get("")
def search(
    q: str = Query(default="", max_length=24),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    """Membres dont le pseudo commence (ou contient) la recherche ; sans recherche, les plus récents."""
    query = select(User).where(User.pseudo.is_not(None), User.is_active.is_(True), User.id != me.id)
    text = q.strip().lower()
    if text:
        escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.where(func.lower(User.pseudo).like(f"%{escaped}%", escape="\\"))
    hidden = com.blocked_ids(db, me.id)
    rows = [u for u in db.scalars(query.order_by(User.created_at.desc()).limit(SEARCH_LIMIT * 2)) if u.id not in hidden]
    rows.sort(key=lambda u: (not u.pseudo.lower().startswith(text), u.pseudo.lower()))
    return [{**com.member_card(u), "relation": relation(db, me, u)} for u in rows[:SEARCH_LIMIT]]


@router.get("/{pseudo}")
def profile(
    pseudo: str,
    request: Request,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    courses: Courses = Depends(_courses),
) -> dict:
    other = _visible(db, me, pseudo)
    vitrine = showcase_of(db, other, request.app.state.lab_catalog, courses)
    published = db.scalar(
        select(func.count())
        .select_from(Post)
        .where(Post.author_id == other.id, Post.published.is_(True), Post.hidden.is_(False))
    )
    return {
        **com.member_card(other),
        "bio": other.bio,
        "xp": other.xp,
        "membre_depuis": other.created_at,
        "accepte_demandes": other.accepts_connections,
        "relation": relation(db, me, other),
        "connexions": len(com.connected_ids(db, other.id)),
        "publications": published or 0,
        "vitrine": {**vitrine, "points": points(vitrine, other)},
    }


@router.get("/{pseudo}/avatar")
def member_avatar(
    pseudo: str,
    request: Request,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    other = _visible(db, me, pseudo)
    avatar = db.get(UserAvatar, other.id)
    if avatar is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucune photo de profil")
    return avatar_response(request, avatar)


@router.post("/{pseudo}/signaler", dependencies=[Depends(require_csrf)])
def report_member(
    pseudo: str,
    body: ReportIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    other = _visible(db, me, pseudo)
    com.report(db, me, "membre", str(other.id), body.motif.strip(), now)
    return {"ok": True}
