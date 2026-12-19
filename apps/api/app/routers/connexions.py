"""Demandes de connexion et blocages entre membres.

Une demande acceptée ouvre les messages privés entre les deux personnes. Garde-fous : un pseudo est obligatoire,
20 demandes par jour au plus, une demande refusée ne peut pas être renvoyée avant 7 jours, une personne peut
refuser toutes les demandes (Réglages), et un blocage efface la connexion et empêche toute nouvelle demande.
"""

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app import audit
from app import communaute as com
from app.db import get_db
from app.deps import get_current_user, get_now, require_csrf
from app.models import Connection, User, UserBlock
from app.notifications import notify

router = APIRouter(prefix="/connexions", tags=["communauté"])
PER_DAY = 20
REFUSAL_COOLDOWN = timedelta(days=7)
EVENT = "connexion_demande"


class RequestIn(BaseModel):
    pseudo: str = Field(min_length=3, max_length=24)
    message: str | None = Field(default=None, max_length=280)


class PseudoIn(BaseModel):
    pseudo: str = Field(min_length=3, max_length=24)


def _target(db: Session, me: User, pseudo: str) -> User:
    other = com.find_member(db, pseudo)
    if other is None or com.is_blocked(db, me.id, other.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Membre introuvable")
    if other.id == me.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Vous ne pouvez pas vous connecter à vous-même")
    return other


def _accept(db: Session, link: Connection, now: datetime) -> None:
    link.status, link.responded_at = "acceptee", now
    accepter = db.get(User, link.addressee_id)
    notify(db, link.requester_id, "connexion_acceptee", {"auteur": accepter.pseudo}, now)


@router.get("")
def overview(me: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    links = db.scalars(
        select(Connection).where(
            Connection.status.in_(("attente", "acceptee")),
            or_(Connection.requester_id == me.id, Connection.addressee_id == me.id),
        )
    ).all()
    blocks = db.scalars(select(UserBlock).where(UserBlock.blocker_id == me.id)).all()
    others = {lk.addressee_id if lk.requester_id == me.id else lk.requester_id for lk in links}
    people = com.members_by_id(db, others | {b.blocked_id for b in blocks})

    def row(link: Connection) -> dict | None:
        other = people.get(link.addressee_id if link.requester_id == me.id else link.requester_id)
        if other is None or not other.is_active or not other.pseudo:
            return None
        return {"id": link.id, "membre": com.member_card(other), "message": link.message, "at": link.created_at}

    def keep(items):
        return [r for r in items if r is not None]

    return {
        "connexions": keep(row(lk) for lk in links if lk.status == "acceptee"),
        "recues": keep(row(lk) for lk in links if lk.status == "attente" and lk.addressee_id == me.id),
        "envoyees": keep(row(lk) for lk in links if lk.status == "attente" and lk.requester_id == me.id),
        "bloques": [com.member_card(people[b.blocked_id]) for b in blocks if b.blocked_id in people],
    }


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def send_request(
    body: RequestIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    com.require_pseudo(me)
    other = _target(db, me, body.pseudo)
    link = com.connection_between(db, me.id, other.id)
    if link is not None and link.status == "acceptee":
        raise HTTPException(status.HTTP_409_CONFLICT, "Vous êtes déjà connectés")
    if link is not None and link.status == "attente":
        if link.requester_id == me.id:
            raise HTTPException(status.HTTP_409_CONFLICT, "Demande déjà envoyée")
        _accept(db, link, now)  # elle m'avait déjà invité : envoyer une demande vaut acceptation
        db.commit()
        return {"id": link.id, "etat": "connecte"}
    refused_recently = link is not None and link.responded_at and now - link.responded_at < REFUSAL_COOLDOWN
    if refused_recently and link.requester_id == me.id:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Demande refusée récemment : réessayez plus tard")
    if not other.accepts_connections:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ce membre n'accepte pas de demandes de connexion")
    if audit.count_recent(db, EVENT, now, timedelta(days=1), subject=str(me.id)) >= PER_DAY:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "20 demandes par jour au plus : réessayez demain")
    message = (body.message or "").strip() or None
    if link is None:
        link = Connection(requester_id=me.id, addressee_id=other.id, created_at=now)
        db.add(link)
    link.requester_id, link.addressee_id = me.id, other.id
    link.status, link.message, link.created_at, link.responded_at = "attente", message, now, None
    db.flush()
    notify(db, other.id, "connexion_demande", {"demande_id": link.id, "auteur": me.pseudo, "message": message}, now)
    audit.record(db, EVENT, now, user_id=me.id, subject=str(me.id))
    db.commit()
    return {"id": link.id, "etat": "envoyee"}


def _pending_for_me(db: Session, me: User, link_id: int) -> Connection:
    link = db.get(Connection, link_id)
    if link is None or link.addressee_id != me.id or link.status != "attente":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Demande introuvable")
    return link


@router.post("/{link_id}/accepter", dependencies=[Depends(require_csrf)])
def accept(
    link_id: int,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    com.require_pseudo(me)
    _accept(db, _pending_for_me(db, me, link_id), now)
    db.commit()
    return {"etat": "connecte"}


@router.post("/{link_id}/refuser", dependencies=[Depends(require_csrf)])
def refuse(
    link_id: int,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    link = _pending_for_me(db, me, link_id)
    link.status, link.responded_at = "refusee", now  # pas de notification : un refus reste discret
    db.commit()
    return {"etat": "aucune"}


@router.delete("/{link_id}", dependencies=[Depends(require_csrf)])
def remove(link_id: int, me: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """Annule ma demande en attente, ou retire une connexion (les messages déjà échangés restent lisibles)."""
    link = db.get(Connection, link_id)
    mine = link is not None and me.id in (link.requester_id, link.addressee_id)
    if not mine or link.status == "refusee" or (link.status == "attente" and link.requester_id != me.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Connexion introuvable")
    db.delete(link)
    db.commit()
    return {"etat": "aucune"}


@router.post("/bloques", dependencies=[Depends(require_csrf)])
def block(
    body: PseudoIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    other = com.find_member(db, body.pseudo)
    if other is None or other.id == me.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Membre introuvable")
    if db.get(UserBlock, (me.id, other.id)) is None:
        db.add(UserBlock(blocker_id=me.id, blocked_id=other.id, created_at=now))
    link = com.connection_between(db, me.id, other.id)
    if link is not None:
        db.delete(link)
    db.commit()
    return {"etat": "bloque"}


@router.delete("/bloques/{pseudo}", dependencies=[Depends(require_csrf)])
def unblock(pseudo: str, me: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    other = com.find_member(db, pseudo)
    if other is not None:
        db.execute(delete(UserBlock).where(UserBlock.blocker_id == me.id, UserBlock.blocked_id == other.id))
        db.commit()
    return {"etat": "aucune"}
