"""Messagerie : messages privés entre membres connectés, groupes de l'équipe et groupes officiels par grade.

- « prive » : deux membres connectés (demande acceptée) ; s'ils ne le sont plus, l'historique reste lisible mais
  on ne peut plus écrire.
- « groupe » : créé par l'équipe (formateur, mentor, admin) : challenge, offres, défis ou libre ; peut être réservé
  aux annonces (seuls les animateurs écrivent). Les animateurs y publient des cartes (challenge, offre, défi).
- « grade » : un groupe officiel par grade (remplace l'ancienne discussion par grade) ; on y accède avec les grades
  obtenus, l'équipe à tous. Les membres y sont inscrits à leur première visite.

Notifications : un message privé met à jour UNE notification par conversation (la cloche n'est pas noyée) et, s'il
reste non lu 15 minutes, déclenche un e-mail (app.rappels, au plus un par conversation et par jour). Dans les
groupes, seules les mentions @pseudo et les nouvelles cartes notifient ; le reste apparaît en non-lus.
Images : réencodées par app.images, lisibles seulement par ceux qui peuvent lire la conversation.
"""

import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, HttpUrl, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import audit
from app import communaute as com
from app.db import get_db
from app.deps import get_current_user, get_now, require_csrf
from app.domain.grades import MAX_LEVEL, grade_for_level
from app.images import encode_image, read_body
from app.models import (
    CardParticipation,
    Connection,
    Conversation,
    ConversationMember,
    Media,
    Message,
    MessageReaction,
    Notification,
    Post,
    User,
)
from app.notifications import notify

router = APIRouter(prefix="/messagerie", tags=["messagerie"])
media_router = APIRouter(prefix="/medias", tags=["messagerie"])

PAGE = 50
MAX_AFTER = 200
MAX_PER_MINUTE = 20
MEDIA_MAX_BYTES = 5 * 1024 * 1024
MEDIA_PER_HOUR = 40
GROUP_MAX_MEMBERS = 2000
BACKGROUNDS = {"kairos", "uni", "prune", "sarcelle", "ambre", "aurore", "nuit", "menthe", "sable"}
CATEGORIES = {"challenge", "offres", "defis", "libre"}
CARD_TYPES = {"challenge", "offre", "defi"}
EXCERPT = 80


# --- Schémas -----------------------------------------------------------------------------------------------------


class CardIn(BaseModel):
    type: str
    titre: str = Field(min_length=3, max_length=100)
    description: str = Field(default="", max_length=1000)
    echeance: datetime | None = None
    lien: HttpUrl | None = None

    @field_validator("type")
    @classmethod
    def _known(cls, value: str) -> str:
        if value not in CARD_TYPES:
            raise ValueError("Carte inconnue")
        return value


class MessageIn(BaseModel):
    body: str = Field(default="", max_length=2000)
    image_id: uuid.UUID | None = None
    reply_to: int | None = None
    carte: CardIn | None = None


class ReadIn(BaseModel):
    message_id: int


class BackgroundIn(BaseModel):
    fond: str | None = None


class EmojiIn(BaseModel):
    emoji: str = Field(min_length=1, max_length=16)

    @field_validator("emoji")
    @classmethod
    def _emoji_only(cls, value: str) -> str:
        if any(c.isascii() and (c.isalnum() or c in "<>&\"'") for c in value):
            raise ValueError("Réaction invalide")
        return value


class PseudoIn(BaseModel):
    pseudo: str = Field(min_length=3, max_length=24)


class ReportIn(BaseModel):
    motif: str = Field(min_length=3, max_length=280)


class GroupIn(BaseModel):
    titre: str = Field(min_length=3, max_length=80)
    description: str | None = Field(default=None, max_length=280)
    icone: str | None = Field(default=None, max_length=16)
    categorie: str = "libre"
    annonce: bool = False
    membres: list[str] = Field(default_factory=list, max_length=200)
    grades: list[int] = Field(default_factory=list, max_length=8)

    @field_validator("categorie")
    @classmethod
    def _category(cls, value: str) -> str:
        if value not in CATEGORIES:
            raise ValueError("Catégorie inconnue")
        return value


class GroupPatch(BaseModel):
    titre: str | None = Field(default=None, min_length=3, max_length=80)
    description: str | None = Field(default=None, max_length=280)
    icone: str | None = Field(default=None, max_length=16)
    annonce: bool | None = None


class MembersIn(BaseModel):
    pseudos: list[str] = Field(default_factory=list, max_length=200)
    grades: list[int] = Field(default_factory=list, max_length=8)


# --- Accès -------------------------------------------------------------------------------------------------------


def pair_key(a: uuid.UUID, b: uuid.UUID) -> str:
    return ":".join(sorted((str(a), str(b))))


def ensure_grade_groups(db: Session, now: datetime) -> None:
    """Crée au besoin les groupes officiels (un par grade) : aussi bien en test que sur une base migrée."""
    existing = set(db.scalars(select(Conversation.grade_level).where(Conversation.kind == "grade")))
    missing = [level for level in range(MAX_LEVEL + 1) if level not in existing]
    for level in missing:
        db.add(
            Conversation(
                kind="grade",
                title=f"Espace {grade_for_level(level).title}",
                description="Groupe officiel du grade : entraide, questions et annonces de l'équipe.",
                icon="🎓",
                grade_level=level,
                created_at=now,
            )
        )
    if missing:
        db.commit()


def _grade_open(user: User, conv: Conversation) -> bool:
    return conv.grade_level is not None and (conv.grade_level <= user.grade_level or com.is_staff(user))


def membership(db: Session, user: User, conv: Conversation, now: datetime) -> ConversationMember | None:
    """Ligne de membre de `user`, créée à la première visite d'un groupe officiel accessible."""
    member = db.get(ConversationMember, (conv.id, user.id))
    if member is None and conv.kind == "grade" and _grade_open(user, conv):
        last = db.scalar(select(func.max(Message.id)).where(Message.conversation_id == conv.id)) or 0
        member = ConversationMember(conversation_id=conv.id, user_id=user.id, joined_at=now, last_read_id=last)
        db.add(member)
        db.flush()
    if member is not None and conv.kind == "grade" and not _grade_open(user, conv):
        return None
    return member


def _open(db: Session, user: User, conv_id: int, now: datetime) -> tuple[Conversation, ConversationMember]:
    conv = db.get(Conversation, conv_id)
    if conv is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation introuvable")
    member = membership(db, user, conv, now)
    if member is None:
        if conv.kind == "grade":
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Espace réservé aux grades supérieurs")
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation introuvable")
    return conv, member


def _other(db: Session, conv: Conversation, user: User) -> User | None:
    if conv.kind != "prive":
        return None
    other_id = db.scalar(
        select(ConversationMember.user_id).where(
            ConversationMember.conversation_id == conv.id, ConversationMember.user_id != user.id
        )
    )
    return db.get(User, other_id) if other_id else None


def can_lead(user: User, conv: Conversation, member: ConversationMember | None) -> bool:
    """Animateur : peut publier des cartes, masquer des messages, gérer le groupe."""
    if conv.kind == "prive":
        return False
    return com.is_staff(user) or (member is not None and member.role == "admin")


def _write_block(db: Session, user: User, conv: Conversation, member: ConversationMember) -> str | None:
    """Raison pour laquelle `user` ne peut pas écrire ici, ou None."""
    if not user.pseudo:
        return com.NO_PSEUDO
    if conv.kind == "prive":
        other = _other(db, conv, user)
        if other is None or not other.is_active:
            return "Ce membre n'est plus disponible."
        if com.is_blocked(db, user.id, other.id) or not com.are_connected(db, user.id, other.id):
            return "Vous n'êtes plus connectés : envoyez une nouvelle demande pour reprendre la conversation."
    if conv.announce and not can_lead(user, conv, member):
        return "Groupe d'annonces : seuls les animateurs y écrivent."
    return None


# --- Lecture -----------------------------------------------------------------------------------------------------


def _unread(db: Session, conv_id: int, member: ConversationMember, user: User) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(Message)
            .where(
                Message.conversation_id == conv_id,
                Message.id > member.last_read_id,
                Message.user_id != user.id,
                Message.hidden.is_(False),
                Message.deleted.is_(False),
            )
        )
        or 0
    )


def _summary(db: Session, user: User, conv: Conversation, member: ConversationMember) -> dict | None:
    other = _other(db, conv, user)
    if conv.kind == "prive" and (other is None or not other.pseudo):
        return None
    last = db.scalar(
        select(Message)
        .where(Message.conversation_id == conv.id, Message.hidden.is_(False))
        .order_by(Message.id.desc())
        .limit(1)
    )
    author = db.get(User, last.user_id) if last else None
    if last is None:
        preview = None
    elif last.deleted:
        preview = "Message supprimé"
    elif last.card:
        preview = f"📌 {last.card.get('titre', '')}"
    elif last.media_id and not last.body:
        preview = "📷 Photo"
    else:
        preview = last.body[:EXCERPT]
    return {
        "id": conv.id,
        "type": conv.kind,
        "titre": other.pseudo if other else conv.title,
        "icone": conv.icon,
        "categorie": conv.category,
        "autre": com.member_card(other) if other else None,
        "dernier": {
            "extrait": preview,
            "auteur": author.pseudo if author else None,
            "moi": author is not None and author.id == user.id,
            "at": last.created_at,
        }
        if last
        else None,
        "non_lus": _unread(db, conv.id, member, user),
        "fond": member.background,
        "activite": conv.last_message_at or conv.created_at,
    }


@router.get("/conversations")
def list_conversations(
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> list[dict]:
    ensure_grade_groups(db, now)
    convs = list(
        db.scalars(
            select(Conversation)
            .join(ConversationMember, ConversationMember.conversation_id == Conversation.id)
            .where(ConversationMember.user_id == me.id)
        )
    )
    known = {c.id for c in convs}
    for conv in db.scalars(select(Conversation).where(Conversation.kind == "grade")):
        if conv.id not in known and _grade_open(me, conv):
            convs.append(conv)
    hidden = com.blocked_ids(db, me.id)
    items = []
    for conv in convs:
        member = membership(db, me, conv, now)
        if member is None:
            continue
        item = _summary(db, me, conv, member)
        if item is None or (item["autre"] and _other(db, conv, me).id in hidden):
            continue
        items.append(item)
    db.commit()
    items.sort(key=lambda i: i["activite"], reverse=True)
    return items


@router.get("/non-lus")
def unread_total(
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Badge de l'icône de messagerie : messages non lus et demandes de connexion reçues (requêtes légères)."""
    members = db.scalars(select(ConversationMember).where(ConversationMember.user_id == me.id)).all()
    total = sum(_unread(db, m.conversation_id, m, me) for m in members)
    requests = db.scalar(
        select(func.count())
        .select_from(Connection)
        .where(Connection.addressee_id == me.id, Connection.status == "attente")
    )
    return {"messages": total, "demandes": requests or 0}


def _media_out(media: Media | None) -> dict | None:
    if media is None:
        return None
    return {"id": str(media.id), "largeur": media.width, "hauteur": media.height}


def _messages_out(db: Session, me: User, rows: list[Message], lead: bool) -> list[dict]:
    if not rows:
        return []
    ids = [m.id for m in rows]
    authors = com.members_by_id(db, {m.user_id for m in rows})
    reactions: dict[int, dict[str, list]] = {}
    for r in db.scalars(select(MessageReaction).where(MessageReaction.message_id.in_(ids))):
        reactions.setdefault(r.message_id, {}).setdefault(r.emoji, []).append(r.user_id)
    medias = {m.id: m for m in db.scalars(select(Media).where(Media.id.in_({r.media_id for r in rows if r.media_id})))}
    replies = {
        m.id: m
        for m in db.scalars(select(Message).where(Message.id.in_({r.reply_to_id for r in rows if r.reply_to_id})))
    }
    reply_authors = com.members_by_id(db, {m.user_id for m in replies.values()})
    card_ids = [m.id for m in rows if m.card]
    counts: dict[int, int] = {}
    mine: set[int] = set()
    if card_ids:
        for p in db.scalars(select(CardParticipation).where(CardParticipation.message_id.in_(card_ids))):
            counts[p.message_id] = counts.get(p.message_id, 0) + 1
            if p.user_id == me.id:
                mine.add(p.message_id)
    out = []
    for m in rows:
        author = authors.get(m.user_id)
        reply = replies.get(m.reply_to_id) if m.reply_to_id else None
        out.append(
            {
                "id": m.id,
                "auteur": com.member_card(author) if author else None,
                "moi": m.user_id == me.id,
                "body": "" if m.deleted else m.body,
                "image": None if m.deleted else _media_out(medias.get(m.media_id)),
                "reponse": {
                    "id": reply.id,
                    "auteur": reply_authors[reply.user_id].pseudo if reply.user_id in reply_authors else None,
                    "extrait": "Message supprimé" if reply.deleted else (reply.body[:EXCERPT] or "📷 Photo"),
                }
                if reply and not reply.hidden
                else None,
                "carte": {**m.card, "participants": counts.get(m.id, 0), "moi_participe": m.id in mine}
                if m.card and not m.deleted
                else None,
                "reactions": [
                    {"emoji": e, "n": len(users), "moi": me.id in users}
                    for e, users in sorted(reactions.get(m.id, {}).items(), key=lambda kv: -len(kv[1]))
                ],
                "at": m.created_at,
                "masque": m.hidden,
                "supprime": m.deleted,
            }
        )
    return out


@router.get("/conversations/{conv_id}")
def read_conversation(
    conv_id: int,
    after: int = Query(default=0, ge=0),
    before: int = Query(default=0, ge=0),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    """En-tête de la conversation et messages : les 50 derniers, ceux après `after` (suivi) ou avant `before`."""
    conv, member = _open(db, me, conv_id, now)
    lead = can_lead(me, conv, member)
    query = select(Message).where(Message.conversation_id == conv.id)
    if not lead:
        query = query.where(Message.hidden.is_(False))
    if after:
        rows = list(db.scalars(query.where(Message.id > after).order_by(Message.id).limit(MAX_AFTER)))
    else:
        if before:
            query = query.where(Message.id < before)
        rows = list(reversed(db.scalars(query.order_by(Message.id.desc()).limit(PAGE)).all()))
    other = _other(db, conv, me)
    other_member = db.get(ConversationMember, (conv.id, other.id)) if other else None
    members = db.scalar(
        select(func.count()).select_from(ConversationMember).where(ConversationMember.conversation_id == conv.id)
    )
    db.commit()
    return {
        "conversation": {
            "id": conv.id,
            "type": conv.kind,
            "titre": other.pseudo if other else conv.title,
            "description": conv.description,
            "icone": conv.icon,
            "categorie": conv.category,
            "annonce": conv.announce,
            "autre": com.member_card(other) if other else None,
            "membres": members or 0,
            "fond": member.background,
            "animateur": lead,
            "ecriture_bloquee": _write_block(db, me, conv, member),
            "lu_par_autre": other_member.last_read_id if other_member else None,
            "dernier_lu": member.last_read_id,
        },
        "messages": _messages_out(db, me, rows, lead),
        "plus_anciens": len(rows) == PAGE and not after,
    }


# --- Écriture ----------------------------------------------------------------------------------------------------


def _notify_private(db: Session, conv: Conversation, author: User, recipient: User, text: str, now: datetime) -> None:
    """Une seule notification non lue par conversation privée : mise à jour à chaque nouveau message."""
    existing = next(
        (
            n
            for n in db.scalars(
                select(Notification).where(
                    Notification.user_id == recipient.id, Notification.kind == "message", Notification.read_at.is_(None)
                )
            )
            if n.payload.get("conversation_id") == conv.id
        ),
        None,
    )
    count = (existing.payload.get("nombre", 1) + 1) if existing else 1
    payload = {"conversation_id": conv.id, "auteur": author.pseudo, "extrait": text[:EXCERPT], "nombre": count}
    if existing is None:
        notify(db, recipient.id, "message", payload, now)
    else:
        existing.payload, existing.created_at = payload, now


@router.post("/prive", dependencies=[Depends(require_csrf)])
def open_private(
    body: PseudoIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    """Ouvre (ou crée) la conversation privée avec un membre connecté."""
    com.require_pseudo(me)
    other = com.find_member(db, body.pseudo)
    if other is None or other.id == me.id or com.is_blocked(db, me.id, other.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Membre introuvable")
    key = pair_key(me.id, other.id)
    conv = db.scalar(select(Conversation).where(Conversation.pair_key == key))
    if conv is None:
        if not com.are_connected(db, me.id, other.id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Connectez-vous d'abord avec ce membre (demande acceptée)")
        conv = Conversation(kind="prive", pair_key=key, created_by=me.id, created_at=now)
        db.add(conv)
        db.flush()
        for user in (me, other):
            db.add(ConversationMember(conversation_id=conv.id, user_id=user.id, joined_at=now))
        db.commit()
    return {"id": conv.id}


@router.post(
    "/conversations/{conv_id}/messages", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)]
)
def post_message(
    conv_id: int,
    body: MessageIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    conv, member = _open(db, me, conv_id, now)
    reason = _write_block(db, me, conv, member)
    if reason:
        raise HTTPException(status.HTTP_403_FORBIDDEN, reason)
    text = body.body.strip()
    if not text and body.image_id is None and body.carte is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Message vide")
    if body.carte is not None and not can_lead(me, conv, member):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Seuls les animateurs du groupe publient des cartes")
    lead = can_lead(me, conv, member)
    recent = audit.count_recent(db, "message_post", now, timedelta(minutes=1), subject=str(me.id))
    if not lead and recent >= MAX_PER_MINUTE:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Doucement : trop de messages en une minute")
    if body.image_id is not None:
        media = db.get(Media, body.image_id)
        used = db.scalar(select(Message.id).where(Message.media_id == body.image_id))
        if media is None or media.owner_id != me.id or media.usage != "message" or used:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Image introuvable")
    if body.reply_to is not None:
        target = db.get(Message, body.reply_to)
        if target is None or target.conversation_id != conv.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Message cité introuvable")
    card = None
    if body.carte is not None:
        card = body.carte.model_dump(mode="json")
        card["titre"], card["description"] = card["titre"].strip(), card["description"].strip()
    message = Message(
        conversation_id=conv.id,
        user_id=me.id,
        body=text,
        media_id=body.image_id,
        reply_to_id=body.reply_to,
        card=card,
        created_at=now,
    )
    db.add(message)
    db.flush()
    conv.last_message_at = now
    member.last_read_id = message.id  # on a forcément lu ce qu'on vient d'écrire
    member.unread_since = None
    others = db.scalars(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conv.id, ConversationMember.user_id != me.id
        )
    ).all()
    for other_member in others:
        if other_member.unread_since is None:
            other_member.unread_since = now
    preview = text or ("📌 " + card["titre"] if card else "📷 Photo")
    if conv.kind == "prive":
        other = _other(db, conv, me)
        if other is not None:
            _notify_private(db, conv, me, other, preview, now)
    else:
        com.notify_mentions(
            db,
            me,
            text,
            lambda target: (
                conv.kind == "grade"
                and _grade_open(target, conv)
                or db.get(ConversationMember, (conv.id, target.id)) is not None
            ),
            {"conversation_id": conv.id, "groupe": conv.title},
            now,
        )
        if card and conv.kind == "groupe":
            for other_member in others:
                notify(
                    db,
                    other_member.user_id,
                    "carte",
                    {"conversation_id": conv.id, "groupe": conv.title, "type": card["type"], "titre": card["titre"]},
                    now,
                )
    audit.record(db, "message_post", now, user_id=me.id, subject=str(me.id))
    db.commit()
    return {"id": message.id}


@router.post("/conversations/{conv_id}/lu", dependencies=[Depends(require_csrf)])
def mark_read(
    conv_id: int,
    body: ReadIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    conv, member = _open(db, me, conv_id, now)
    last = db.scalar(select(func.max(Message.id)).where(Message.conversation_id == conv.id)) or 0
    member.last_read_id = max(member.last_read_id, min(body.message_id, last))
    if member.last_read_id >= last:
        member.unread_since = None
        for n in db.scalars(
            select(Notification).where(
                Notification.user_id == me.id, Notification.kind == "message", Notification.read_at.is_(None)
            )
        ):
            if n.payload.get("conversation_id") == conv.id:
                n.read_at = now
    db.commit()
    return {"dernier_lu": member.last_read_id}


@router.put("/conversations/{conv_id}/fond", dependencies=[Depends(require_csrf)])
def set_background(
    conv_id: int,
    body: BackgroundIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    """Fond de la conversation, propre à chacun (comme WhatsApp) : un fond prédéfini, ou None pour celui par défaut."""
    if body.fond is not None and body.fond not in BACKGROUNDS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Fond inconnu")
    _conv, member = _open(db, me, conv_id, now)
    member.background = body.fond
    db.commit()
    return {"fond": member.background}


def _message_for(db: Session, me: User, message_id: int, now: datetime):
    message = db.get(Message, message_id)
    if message is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message introuvable")
    conv, member = _open(db, me, message.conversation_id, now)
    if message.hidden and not can_lead(me, conv, member):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message introuvable")
    return message, conv, member


@router.post("/messages/{message_id}/reactions", dependencies=[Depends(require_csrf)])
def react(
    message_id: int,
    body: EmojiIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    """Une réaction par personne : la même l'enlève, une autre la remplace."""
    message, _conv, _member = _message_for(db, me, message_id, now)
    com.require_pseudo(me)
    current = db.get(MessageReaction, (message.id, me.id))
    if current is not None and current.emoji == body.emoji:
        db.delete(current)
    elif current is not None:
        current.emoji = body.emoji
    else:
        db.add(MessageReaction(message_id=message.id, user_id=me.id, emoji=body.emoji))
    db.commit()
    return {"ok": True}


@router.post("/messages/{message_id}/participer", dependencies=[Depends(require_csrf)])
def participate(
    message_id: int,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    message, _conv, _member = _message_for(db, me, message_id, now)
    if not message.card or message.deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Carte introuvable")
    current = db.get(CardParticipation, (message.id, me.id))
    if current is None:
        db.add(CardParticipation(message_id=message.id, user_id=me.id, created_at=now))
    else:
        db.delete(current)
    db.commit()
    return {"moi_participe": current is None}


@router.post("/messages/{message_id}/masquer", dependencies=[Depends(require_csrf)])
def hide_message(
    message_id: int,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    message, conv, member = _message_for(db, me, message_id, now)
    if not can_lead(me, conv, member):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Réservé aux animateurs du groupe")
    message.hidden = not message.hidden
    audit.record(db, "chat_moderation", now, user_id=me.id, detail=f"message {message_id} masqué={message.hidden}")
    db.commit()
    return {"id": message.id, "masque": message.hidden}


@router.delete("/messages/{message_id}", dependencies=[Depends(require_csrf)])
def delete_message(
    message_id: int,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    """Supprime son propre message : « Message supprimé » reste affiché, le texte et l'image sont effacés."""
    message, _conv, _member = _message_for(db, me, message_id, now)
    if message.user_id != me.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Vous ne pouvez supprimer que vos messages")
    media = db.get(Media, message.media_id) if message.media_id else None
    message.deleted, message.body, message.card, message.media_id = True, "", None, None
    if media is not None:
        db.delete(media)
    db.commit()
    return {"id": message.id, "supprime": True}


@router.post("/messages/{message_id}/signaler", dependencies=[Depends(require_csrf)])
def report_message(
    message_id: int,
    body: ReportIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    message, _conv, _member = _message_for(db, me, message_id, now)
    com.report(db, me, "message", str(message.id), body.motif.strip(), now)
    return {"ok": True}


# --- Groupes (équipe) --------------------------------------------------------------------------------------------


def _members_to_add(db: Session, pseudos: list[str], grades: list[int]) -> list[User]:
    found: dict[uuid.UUID, User] = {}
    for pseudo in pseudos:
        user = com.find_member(db, pseudo)
        if user is not None:
            found[user.id] = user
    if grades:
        for user in db.scalars(
            select(User).where(User.grade_level.in_(grades), User.is_active.is_(True), User.pseudo.is_not(None))
        ):
            found[user.id] = user
    return list(found.values())


def _add_members(db: Session, conv: Conversation, users: list[User], adder: User, now: datetime) -> int:
    current = db.scalar(
        select(func.count()).select_from(ConversationMember).where(ConversationMember.conversation_id == conv.id)
    )
    added = 0
    for user in users:
        if db.get(ConversationMember, (conv.id, user.id)) is not None:
            continue
        if (current or 0) + added >= GROUP_MAX_MEMBERS:
            raise HTTPException(status.HTTP_409_CONFLICT, f"Un groupe compte {GROUP_MAX_MEMBERS} membres au plus")
        db.add(ConversationMember(conversation_id=conv.id, user_id=user.id, joined_at=now))
        if user.id != adder.id:
            payload = {"conversation_id": conv.id, "groupe": conv.title, "auteur": adder.pseudo}
            notify(db, user.id, "groupe", payload, now)
        added += 1
    return added


def _group_for_lead(db: Session, me: User, conv_id: int, now: datetime) -> Conversation:
    conv, member = _open(db, me, conv_id, now)
    if conv.kind != "groupe" or not can_lead(me, conv, member):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Réservé aux animateurs du groupe")
    return conv


@router.post("/groupes", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def create_group(
    body: GroupIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    if not com.is_staff(me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Seule l'équipe pédagogique crée des groupes")
    com.require_pseudo(me)
    conv = Conversation(
        kind="groupe",
        title=body.titre.strip(),
        description=(body.description or "").strip() or None,
        icon=body.icone or {"challenge": "🏁", "offres": "💼", "defis": "⚔️"}.get(body.categorie, "💬"),
        category=body.categorie,
        announce=body.annonce,
        created_by=me.id,
        created_at=now,
        last_message_at=now,
    )
    db.add(conv)
    db.flush()
    db.add(ConversationMember(conversation_id=conv.id, user_id=me.id, role="admin", joined_at=now))
    added = _add_members(db, conv, _members_to_add(db, body.membres, body.grades), me, now)
    db.commit()
    return {"id": conv.id, "ajoutes": added}


@router.put("/groupes/{conv_id}", dependencies=[Depends(require_csrf)])
def update_group(
    conv_id: int,
    body: GroupPatch,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    conv = _group_for_lead(db, me, conv_id, now)
    if body.titre is not None:
        conv.title = body.titre.strip()
    if "description" in body.model_fields_set:
        conv.description = (body.description or "").strip() or None
    if body.icone is not None:
        conv.icon = body.icone
    if body.annonce is not None:
        conv.announce = body.annonce
    db.commit()
    return {"id": conv.id}


@router.get("/conversations/{conv_id}/membres")
def list_members(
    conv_id: int,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> list[dict]:
    conv, _member = _open(db, me, conv_id, now)
    rows = db.execute(
        select(ConversationMember, User)
        .join(User, User.id == ConversationMember.user_id)
        .where(ConversationMember.conversation_id == conv.id, User.is_active.is_(True), User.pseudo.is_not(None))
        .order_by(ConversationMember.role, User.pseudo)
        .limit(500)
    ).all()
    db.commit()
    return [{**com.member_card(u), "role": m.role} for m, u in rows]


@router.post("/groupes/{conv_id}/membres", dependencies=[Depends(require_csrf)])
def add_members(
    conv_id: int,
    body: MembersIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    conv = _group_for_lead(db, me, conv_id, now)
    added = _add_members(db, conv, _members_to_add(db, body.pseudos, body.grades), me, now)
    db.commit()
    return {"ajoutes": added}


@router.delete("/groupes/{conv_id}/membres/{pseudo}", dependencies=[Depends(require_csrf)])
def remove_member(
    conv_id: int,
    pseudo: str,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    """Un animateur retire un membre ; chacun peut quitter un groupe (son propre pseudo)."""
    conv, member = _open(db, me, conv_id, now)
    target = com.find_member(db, pseudo)
    if conv.kind != "groupe" or target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Membre introuvable")
    if target.id != me.id and not can_lead(me, conv, member):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Réservé aux animateurs du groupe")
    row = db.get(ConversationMember, (conv.id, target.id))
    if row is not None:
        db.delete(row)
    db.commit()
    return {"ok": True}


# --- Images ------------------------------------------------------------------------------------------------------


def _store_media(db: Session, owner: User, usage: str, raw: bytes, now: datetime) -> dict:
    if audit.count_recent(db, "media_upload", now, timedelta(hours=1), subject=str(owner.id)) >= MEDIA_PER_HOUR:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Trop d'images envoyées : réessayez dans une heure")
    content, width, height = encode_image(raw)
    media = Media(owner_id=owner.id, usage=usage, content=content, width=width, height=height, created_at=now)
    db.add(media)
    audit.record(db, "media_upload", now, user_id=owner.id, subject=str(owner.id))
    db.commit()
    return {"id": str(media.id), "largeur": width, "hauteur": height}


@media_router.post("", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
async def upload_media(
    request: Request,
    usage: str = Query(pattern="^(message|publication)$"),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    """Corps de la requête : l'image brute (JPEG, PNG ou WebP, 5 Mo au plus), réencodée en WebP."""
    com.require_pseudo(me)
    raw = await read_body(request, MEDIA_MAX_BYTES)
    return await run_in_threadpool(_store_media, db, me, usage, raw, now)


def media_readable(db: Session, me: User, media: Media, now: datetime) -> bool:
    if media.owner_id == me.id:
        return True
    if media.usage == "publication":
        post = db.scalar(select(Post).where((Post.cover_id == media.id) | Post.body.contains(str(media.id))).limit(1))
        return post is not None and post.published and not post.hidden and not com.is_blocked(db, me.id, media.owner_id)
    message = db.scalar(select(Message).where(Message.media_id == media.id))
    if message is None:
        return False
    conv = db.get(Conversation, message.conversation_id)
    member = membership(db, me, conv, now) if conv else None
    return member is not None and (not message.hidden or can_lead(me, conv, member))


@media_router.get("/{media_id}")
def read_media(
    media_id: uuid.UUID,
    request: Request,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> Response:
    media = db.get(Media, media_id)
    if media is None or not media_readable(db, me, media, now):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image introuvable")
    db.commit()
    etag = f'"{media.id}"'  # une image n'est jamais modifiée : son identifiant suffit
    headers = {"ETag": etag, "Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    return Response(media.content, media_type="image/webp", headers=headers)
