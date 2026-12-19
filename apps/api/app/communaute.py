"""Briques communes de la communauté : carte de membre, blocages, connexions, mentions, signalements.

Confidentialité (docs/produit/mecaniques.md, section 10) : les autres ne voient que le pseudo, l'avatar, le grade,
la bio et les récompenses, jamais le nom ni l'e-mail. Il faut donc un pseudo pour écrire ou être trouvé.
Appelé par routers/membres.py, routers/connexions.py, routers/messagerie.py et routers/publications.py.
"""

import re
import uuid
from collections.abc import Iterable
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.grades import grade_for_level
from app.models import Connection, Report, Role, User, UserBlock
from app.notifications import notify

STAFF = (Role.MENTOR, Role.FORMATEUR, Role.ADMIN)
# @pseudo : pas collé à un mot, un point ou une arobase (donc pas une adresse e-mail), mêmes caractères que les pseudos.
MENTION = re.compile(r"(?<![\w.@-])@([A-Za-z0-9_.-]{3,24})")
MAX_MENTIONS = 5
EXCERPT = 80
REPORT_KINDS = {"message", "publication", "commentaire", "membre"}
NO_PSEUDO = "Choisissez d'abord un pseudo dans les Réglages : c'est votre nom dans la communauté."


def is_staff(user: User) -> bool:
    return user.role in {str(r) for r in STAFF}


def require_pseudo(user: User) -> None:
    if not user.pseudo:
        raise HTTPException(status.HTTP_409_CONFLICT, NO_PSEUDO)


def member_card(user: User) -> dict:
    """Ce que les autres voient d'une personne, partout dans la communauté."""
    return {
        "pseudo": user.pseudo,
        "avatar_version": user.avatar_version,
        "grade": user.grade_level,
        "grade_titre": grade_for_level(user.grade_level).title,
        "equipe": is_staff(user),
    }


def find_member(db: Session, pseudo: str) -> User | None:
    if not pseudo or len(pseudo) > 24:
        return None
    return db.scalar(select(User).where(func.lower(User.pseudo) == pseudo.lower(), User.is_active.is_(True)))


def blocked_ids(db: Session, user_id: uuid.UUID) -> set[uuid.UUID]:
    """Personnes bloquées par `user_id` ou qui l'ont bloqué : elles ne se voient plus."""
    rows = db.execute(
        select(UserBlock.blocker_id, UserBlock.blocked_id).where(
            or_(UserBlock.blocker_id == user_id, UserBlock.blocked_id == user_id)
        )
    ).all()
    return {b if a == user_id else a for a, b in rows}


def is_blocked(db: Session, a: uuid.UUID, b: uuid.UUID) -> bool:
    return b in blocked_ids(db, a)


def connection_between(db: Session, a: uuid.UUID, b: uuid.UUID) -> Connection | None:
    return db.scalar(
        select(Connection).where(
            or_(
                and_(Connection.requester_id == a, Connection.addressee_id == b),
                and_(Connection.requester_id == b, Connection.addressee_id == a),
            )
        )
    )


def are_connected(db: Session, a: uuid.UUID, b: uuid.UUID) -> bool:
    link = connection_between(db, a, b)
    return link is not None and link.status == "acceptee"


def connected_ids(db: Session, user_id: uuid.UUID) -> set[uuid.UUID]:
    rows = db.execute(
        select(Connection.requester_id, Connection.addressee_id).where(
            Connection.status == "acceptee",
            or_(Connection.requester_id == user_id, Connection.addressee_id == user_id),
        )
    ).all()
    return {b if a == user_id else a for a, b in rows}


def mentioned(text: str) -> list[str]:
    pseudos: list[str] = []
    for found in MENTION.findall(text):
        pseudo = found.rstrip(".-").lower()  # « @marie. » en fin de phrase : le point n'appartient pas au pseudo
        if len(pseudo) >= 3 and pseudo not in pseudos:
            pseudos.append(pseudo)
    return pseudos


def notify_mentions(
    db: Session,
    author: User,
    text: str,
    can_read,
    payload: dict,
    now: datetime,
) -> None:
    """Prévient (cloche) les personnes citées par @pseudo qui peuvent lire le texte (`can_read(user)`).

    Jamais l'auteur lui-même, jamais un compte désactivé ou bloqué, jamais quelqu'un qui ne pourrait pas lire le
    texte : une mention ne doit pas révéler un espace fermé. Au plus 5 personnes, pour ne pas inonder la cloche.
    """
    pseudos = mentioned(text)
    if not pseudos:
        return
    hidden = blocked_ids(db, author.id)
    candidates = db.scalars(
        select(User).where(func.lower(User.pseudo).in_(pseudos), User.is_active.is_(True), User.id != author.id)
    ).all()
    sent = 0
    for target in candidates:
        if target.id in hidden or not can_read(target):
            continue
        if sent >= MAX_MENTIONS:
            break
        notify(db, target.id, "mention", {**payload, "auteur": author.pseudo, "extrait": text[:EXCERPT]}, now)
        sent += 1


def report(db: Session, reporter: User, kind: str, target_id: str, reason: str, now: datetime) -> None:
    """Signalement à l'équipe ; signaler deux fois la même chose ne crée pas de doublon."""
    if kind not in REPORT_KINDS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Signalement inconnu")
    db.add(Report(reporter_id=reporter.id, target_kind=kind, target_id=target_id, reason=reason, created_at=now))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()


def members_by_id(db: Session, ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, User]:
    wanted = set(ids)
    if not wanted:
        return {}
    return {u.id: u for u in db.scalars(select(User).where(User.id.in_(wanted)))}
