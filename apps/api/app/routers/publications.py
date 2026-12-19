"""Publications de la communauté (blog) : articles en blocs, réactions, commentaires, enregistrements, modération.

Le contenu est un document de l'éditeur en blocs (le même que le bloc-notes) validé par app.notes_content, avec en
plus le bloc image (images envoyées sur la plateforme seulement). Seuls les membres connectés lisent les
publications ; un brouillon n'est visible que de son auteur ; une publication masquée par l'équipe ne l'est plus que
de son auteur et de l'équipe. Notifications : commentaire et réponse (une par commentaire), réactions (une seule
notification non lue par publication, mise à jour), mentions @pseudo dans les commentaires.
"""

import copy
import re
import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app import audit
from app import communaute as com
from app.db import get_db
from app.deps import get_current_user, get_now, require_csrf
from app.models import Media, Notification, Post, PostBookmark, PostComment, PostReaction, User
from app.notes_content import ContentError, to_markdown, validate
from app.notifications import notify

router = APIRouter(prefix="/publications", tags=["publications"])
comment_router = APIRouter(prefix="/commentaires", tags=["publications"])

KINDS = {"astuce", "retour", "question", "opportunite"}
MODULE = re.compile(r"^[a-z0-9-]{2,24}$")
PAGE = 20
POSTS_PER_HOUR = 6
COMMENTS_PER_MINUTE = 10
EXCERPT = 220
MARKDOWN_NOISE = re.compile(r"!\[[^\]]*\]\([^)]*\)|[#*_>`|]|\[([^\]]*)\]\([^)]*\)")


def _check_kind(value: str | None) -> str | None:
    if value is not None and value not in KINDS:
        raise ValueError("Type de publication inconnu")
    return value


def _check_module(value: str | None) -> str | None:
    if value is not None and not MODULE.match(value):
        raise ValueError("Module inconnu")
    return value


def _check_emoji(value: str) -> str:
    if any(c.isascii() and (c.isalnum() or c in "<>&\"'") for c in value):
        raise ValueError("Réaction invalide")
    return value


class PostIn(BaseModel):
    titre: str = Field(min_length=3, max_length=140)
    content: dict
    module: str | None = None
    type: str = "astuce"
    couverture_id: uuid.UUID | None = None
    publier: bool = False

    _kind = field_validator("type")(_check_kind)
    _module = field_validator("module")(_check_module)


class PostPatch(BaseModel):
    titre: str | None = Field(default=None, min_length=3, max_length=140)
    content: dict | None = None
    module: str | None = None
    type: str | None = None
    couverture_id: uuid.UUID | None = None
    publier: bool | None = None

    _kind = field_validator("type")(_check_kind)
    _module = field_validator("module")(_check_module)


class EmojiIn(BaseModel):
    emoji: str = Field(min_length=1, max_length=16)

    _emoji = field_validator("emoji")(_check_emoji)


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)
    parent_id: int | None = None


class ReportIn(BaseModel):
    motif: str = Field(min_length=3, max_length=280)


# --- Aides -------------------------------------------------------------------------------------------------------


def _excerpt(body: str) -> str:
    text = MARKDOWN_NOISE.sub(lambda m: m.group(1) or "", body)
    text = " ".join(text.split())
    return text[:EXCERPT] + ("…" if len(text) > EXCERPT else "")


def _visible_query(hidden_authors: set[uuid.UUID]):
    query = (
        select(Post)
        .join(User, User.id == Post.author_id)
        .where(Post.published.is_(True), Post.hidden.is_(False), User.is_active.is_(True))
    )
    if hidden_authors:
        query = query.where(Post.author_id.not_in(hidden_authors))
    return query


def _readable(db: Session, me: User, post: Post | None) -> Post:
    if post is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Publication introuvable")
    if post.author_id == me.id or com.is_staff(me):
        return post
    author = db.get(User, post.author_id)
    if not post.published or post.hidden or not author.is_active or com.is_blocked(db, me.id, post.author_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Publication introuvable")
    return post


def _cards(db: Session, me: User, posts: list[Post]) -> list[dict]:
    if not posts:
        return []
    ids = [p.id for p in posts]
    authors = com.members_by_id(db, {p.author_id for p in posts})
    reactions = dict(
        db.execute(
            select(PostReaction.post_id, func.count())
            .where(PostReaction.post_id.in_(ids))
            .group_by(PostReaction.post_id)
        ).all()
    )
    comments = dict(
        db.execute(
            select(PostComment.post_id, func.count())
            .where(PostComment.post_id.in_(ids), PostComment.hidden.is_(False), PostComment.deleted.is_(False))
            .group_by(PostComment.post_id)
        ).all()
    )
    saved = set(
        db.scalars(select(PostBookmark.post_id).where(PostBookmark.post_id.in_(ids), PostBookmark.user_id == me.id))
    )
    mine = dict(
        db.execute(
            select(PostReaction.post_id, PostReaction.emoji).where(
                PostReaction.post_id.in_(ids), PostReaction.user_id == me.id
            )
        ).all()
    )
    out = []
    for p in posts:
        author = authors.get(p.author_id)
        words = len(p.body.split())
        out.append(
            {
                "id": str(p.id),
                "titre": p.title,
                "extrait": _excerpt(p.body),
                "couverture": str(p.cover_id) if p.cover_id else None,
                "module": p.module,
                "type": p.kind,
                "auteur": com.member_card(author) if author else None,
                "publiee": p.published,
                "masquee": p.hidden,
                "at": p.published_at or p.updated_at,
                "modifiee": p.updated_at,
                "lecture_min": max(1, round(words / 200)),
                "reactions": reactions.get(p.id, 0),
                "commentaires": comments.get(p.id, 0),
                "enregistree": p.id in saved,
                "ma_reaction": mine.get(p.id),
                "moi": p.author_id == me.id,
            }
        )
    return out


def _apply_content(post: Post, content: dict, tz: str) -> None:
    try:
        validate(content, allow_images=True)
    except ContentError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    post.content = copy.deepcopy(content)
    post.body = to_markdown(post.content, tz)


def _check_cover(db: Session, me: User, cover_id: uuid.UUID | None) -> None:
    if cover_id is None:
        return
    media = db.get(Media, cover_id)
    if media is None or media.owner_id != me.id or media.usage != "publication":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image de couverture introuvable")


def _grouped_notification(db: Session, user_id: uuid.UUID, kind: str, payload: dict, now: datetime) -> None:
    """Une seule notification non lue par publication pour ce type : mise à jour plutôt que répétée."""
    existing = next(
        (
            n
            for n in db.scalars(
                select(Notification).where(
                    Notification.user_id == user_id, Notification.kind == kind, Notification.read_at.is_(None)
                )
            )
            if n.payload.get("publication_id") == payload["publication_id"]
        ),
        None,
    )
    if existing is None:
        notify(db, user_id, kind, {**payload, "nombre": 1}, now)
    else:
        existing.payload = {**payload, "nombre": existing.payload.get("nombre", 1) + 1}
        existing.created_at = now


# --- Lecture -----------------------------------------------------------------------------------------------------


@router.get("")
def feed(
    module: str | None = Query(default=None, max_length=24),
    type: str | None = Query(default=None, max_length=16),
    q: str = Query(default="", max_length=80),
    tri: str = Query(default="recent", pattern="^(recent|populaire)$"),
    auteur: str | None = Query(default=None, max_length=24),
    filtre: str | None = Query(default=None, pattern="^(connexions|enregistrees|miennes)$"),
    page: int = Query(default=0, ge=0, le=500),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if filtre == "miennes":
        query = select(Post).where(Post.author_id == me.id)
    else:
        query = _visible_query(com.blocked_ids(db, me.id))
    if module:
        query = query.where(Post.module == module)
    if type:
        query = query.where(Post.kind == type)
    if auteur:
        author = com.find_member(db, auteur)
        query = query.where(Post.author_id == (author.id if author else uuid.uuid4()))
    if filtre == "connexions":
        query = query.where(Post.author_id.in_(com.connected_ids(db, me.id) or {uuid.uuid4()}))
    if filtre == "enregistrees":
        query = query.where(Post.id.in_(select(PostBookmark.post_id).where(PostBookmark.user_id == me.id)))
    text = q.strip().lower()
    if text:
        escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        query = query.where(
            or_(func.lower(Post.title).like(pattern, escape="\\"), func.lower(Post.body).like(pattern, escape="\\"))
        )
    if tri == "populaire":
        reactions = select(func.count()).select_from(PostReaction).where(PostReaction.post_id == Post.id)
        comments = (
            select(func.count())
            .select_from(PostComment)
            .where(PostComment.post_id == Post.id, PostComment.deleted.is_(False))
        )
        score = reactions.scalar_subquery() + comments.scalar_subquery()
        query = query.order_by(score.desc(), Post.published_at.desc())
    else:
        query = query.order_by(func.coalesce(Post.published_at, Post.updated_at).desc())
    rows = list(db.scalars(query.offset(page * PAGE).limit(PAGE + 1)))
    return {"items": _cards(db, me, rows[:PAGE]), "suite": len(rows) > PAGE}


@router.get("/{post_id}")
def read_post(
    post_id: uuid.UUID,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    post = _readable(db, me, db.get(Post, post_id))
    breakdown = db.execute(
        select(PostReaction.emoji, func.count()).where(PostReaction.post_id == post.id).group_by(PostReaction.emoji)
    ).all()
    return {
        **_cards(db, me, [post])[0],
        "content": post.content,
        "detail_reactions": sorted(({"emoji": e, "n": n} for e, n in breakdown), key=lambda r: -r["n"]),
        "equipe": com.is_staff(me),
    }


# --- Écriture ----------------------------------------------------------------------------------------------------


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def create_post(
    body: PostIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    com.require_pseudo(me)
    if audit.count_recent(db, "post_create", now, timedelta(hours=1), subject=str(me.id)) >= POSTS_PER_HOUR:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Trop de publications en une heure")
    _check_cover(db, me, body.couverture_id)
    post = Post(
        author_id=me.id,
        title=body.titre.strip(),
        module=body.module,
        kind=body.type,
        cover_id=body.couverture_id,
        published=body.publier,
        published_at=now if body.publier else None,
        created_at=now,
        updated_at=now,
    )
    _apply_content(post, body.content, me.timezone)
    db.add(post)
    audit.record(db, "post_create", now, user_id=me.id, subject=str(me.id))
    db.commit()
    return {"id": str(post.id)}


@router.put("/{post_id}", dependencies=[Depends(require_csrf)])
def update_post(
    post_id: uuid.UUID,
    body: PostPatch,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    post = db.get(Post, post_id)
    if post is None or post.author_id != me.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Publication introuvable")
    fields = body.model_fields_set
    if body.titre is not None:
        post.title = body.titre.strip()
    if body.content is not None:
        _apply_content(post, body.content, me.timezone)
    if "module" in fields:
        post.module = body.module
    if body.type is not None:
        post.kind = body.type
    if "couverture_id" in fields:
        _check_cover(db, me, body.couverture_id)
        post.cover_id = body.couverture_id
    if body.publier is not None:
        if body.publier and not post.published:
            com.require_pseudo(me)
            post.published_at = post.published_at or now
        post.published = body.publier
    post.updated_at = now
    db.commit()
    return {"id": str(post.id)}


@router.delete("/{post_id}", dependencies=[Depends(require_csrf)])
def delete_post(
    post_id: uuid.UUID,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    post = db.get(Post, post_id)
    if post is None or (post.author_id != me.id and not com.is_staff(me)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Publication introuvable")
    if post.author_id != me.id:
        audit.record(db, "post_moderation", now, user_id=me.id, detail=f"publication {post.id} supprimée")
    db.delete(post)
    db.commit()
    return {"ok": True}


@router.post("/{post_id}/reactions", dependencies=[Depends(require_csrf)])
def react(
    post_id: uuid.UUID,
    body: EmojiIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    """Une réaction par personne : la même l'enlève, une autre la remplace."""
    com.require_pseudo(me)
    post = _readable(db, me, db.get(Post, post_id))
    current = db.get(PostReaction, (post.id, me.id))
    mine: str | None = body.emoji
    if current is not None and current.emoji == body.emoji:
        db.delete(current)
        mine = None
    elif current is not None:
        current.emoji = body.emoji
    else:
        db.add(PostReaction(post_id=post.id, user_id=me.id, emoji=body.emoji, created_at=now))
        if post.author_id != me.id:
            payload = {"publication_id": str(post.id), "titre": post.title[:80], "auteur": me.pseudo}
            payload["emoji"] = body.emoji
            _grouped_notification(db, post.author_id, "reaction", payload, now)
    db.commit()
    return {"ma_reaction": mine}


@router.post("/{post_id}/enregistrer", dependencies=[Depends(require_csrf)])
def bookmark(
    post_id: uuid.UUID,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    post = _readable(db, me, db.get(Post, post_id))
    current = db.get(PostBookmark, (post.id, me.id))
    if current is None:
        db.add(PostBookmark(post_id=post.id, user_id=me.id, created_at=now))
    else:
        db.delete(current)
    db.commit()
    return {"enregistree": current is None}


@router.post("/{post_id}/masquer", dependencies=[Depends(require_csrf)])
def hide_post(
    post_id: uuid.UUID,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    if not com.is_staff(me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Réservé à l'équipe")
    post = db.get(Post, post_id)
    if post is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Publication introuvable")
    post.hidden = not post.hidden
    audit.record(db, "post_moderation", now, user_id=me.id, detail=f"publication {post.id} masquée={post.hidden}")
    db.commit()
    return {"masquee": post.hidden}


@router.post("/{post_id}/signaler", dependencies=[Depends(require_csrf)])
def report_post(
    post_id: uuid.UUID,
    body: ReportIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    post = _readable(db, me, db.get(Post, post_id))
    com.report(db, me, "publication", str(post.id), body.motif.strip(), now)
    return {"ok": True}


# --- Commentaires ------------------------------------------------------------------------------------------------


def _comment_out(comment: PostComment, author: User | None, me: User) -> dict:
    gone = comment.deleted
    return {
        "id": comment.id,
        "parent_id": comment.parent_id,
        "auteur": com.member_card(author) if author and not gone else None,
        "body": "" if gone else comment.body,
        "at": comment.created_at,
        "moi": comment.user_id == me.id,
        "supprime": gone,
        "masque": comment.hidden,
    }


@router.get("/{post_id}/commentaires")
def list_comments(
    post_id: uuid.UUID,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    post = _readable(db, me, db.get(Post, post_id))
    query = select(PostComment).where(PostComment.post_id == post.id)
    if not com.is_staff(me):
        query = query.where(PostComment.hidden.is_(False))
    rows = list(db.scalars(query.order_by(PostComment.id).limit(1000)))
    hidden = com.blocked_ids(db, me.id)
    authors = com.members_by_id(db, {c.user_id for c in rows})
    return [_comment_out(c, authors.get(c.user_id), me) for c in rows if c.user_id not in hidden]


@router.post("/{post_id}/commentaires", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def add_comment(
    post_id: uuid.UUID,
    body: CommentIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    com.require_pseudo(me)
    post = _readable(db, me, db.get(Post, post_id))
    if not post.published:
        raise HTTPException(status.HTTP_409_CONFLICT, "Publiez l'article avant de le commenter")
    if audit.count_recent(db, "comment_post", now, timedelta(minutes=1), subject=str(me.id)) >= COMMENTS_PER_MINUTE:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Doucement : trop de commentaires en une minute")
    replied_to = None
    if body.parent_id is not None:
        replied_to = db.get(PostComment, body.parent_id)
        if replied_to is None or replied_to.post_id != post.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Commentaire introuvable")
    # Un seul niveau de réponses : répondre à une réponse revient à répondre dans le fil d'origine.
    root = replied_to.parent_id or replied_to.id if replied_to else None
    text = body.body.strip()
    comment = PostComment(post_id=post.id, user_id=me.id, parent_id=root, body=text, created_at=now)
    db.add(comment)
    db.flush()
    payload = {"publication_id": str(post.id), "titre": post.title[:80], "auteur": me.pseudo, "extrait": text[:80]}
    told = {me.id}
    if post.author_id not in told:
        notify(db, post.author_id, "commentaire", payload, now)
        told.add(post.author_id)
    if replied_to is not None and replied_to.user_id not in told and not replied_to.deleted:
        notify(db, replied_to.user_id, "reponse", payload, now)
        told.add(replied_to.user_id)
    com.notify_mentions(
        db,
        me,
        text,
        lambda target: target.id not in told and not com.is_blocked(db, target.id, post.author_id),
        {"publication_id": str(post.id), "titre": post.title[:80]},
        now,
    )
    audit.record(db, "comment_post", now, user_id=me.id, subject=str(me.id))
    db.commit()
    return _comment_out(comment, me, me)


def _comment(db: Session, me: User, comment_id: int) -> PostComment:
    comment = db.get(PostComment, comment_id)
    if comment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Commentaire introuvable")
    _readable(db, me, db.get(Post, comment.post_id))
    return comment


@comment_router.delete("/{comment_id}", dependencies=[Depends(require_csrf)])
def delete_comment(
    comment_id: int,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    comment = _comment(db, me, comment_id)
    if comment.user_id != me.id and not com.is_staff(me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Vous ne pouvez supprimer que vos commentaires")
    comment.deleted, comment.body = True, ""
    db.commit()
    return {"supprime": True}


@comment_router.post("/{comment_id}/masquer", dependencies=[Depends(require_csrf)])
def hide_comment(
    comment_id: int,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    if not com.is_staff(me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Réservé à l'équipe")
    comment = _comment(db, me, comment_id)
    comment.hidden = not comment.hidden
    detail = f"commentaire {comment.id} masqué={comment.hidden}"
    audit.record(db, "comment_moderation", now, user_id=me.id, detail=detail)
    db.commit()
    return {"masque": comment.hidden}


@comment_router.post("/{comment_id}/signaler", dependencies=[Depends(require_csrf)])
def report_comment(
    comment_id: int,
    body: ReportIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    comment = _comment(db, me, comment_id)
    com.report(db, me, "commentaire", str(comment.id), body.motif.strip(), now)
    return {"ok": True}
