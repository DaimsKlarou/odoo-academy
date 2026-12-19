"""Photo de profil : envoi, lecture et suppression (règle 11 : contrôle des fichiers envoyés).

Le fichier envoyé n'est jamais conservé ni servi tel quel. Le serveur vérifie son type par signature (pas par
extension ni par en-tête), refuse les images trop lourdes ou trop grandes, puis la décode, la recadre en carré,
la redimensionne en 256 x 256 et la réencode en WebP (app/images.py). La photo est lisible par son propriétaire
ici, et par les membres connectés sur le profil public quand la personne a choisi un pseudo (routers/membres.py).
"""

import hashlib
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app import audit
from app.db import get_db
from app.deps import get_current_user, get_now, require_csrf
from app.images import encode_avatar, read_body
from app.models import User, UserAvatar
from app.schemas import UserOut

router = APIRouter(tags=["avatar"])

MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 Mo
CHANGES_PER_HOUR = 10


def avatar_response(request: Request, avatar: UserAvatar) -> Response:
    """Réponse image avec ETag : jamais mise en cache partagée, mais revalidée (304) plutôt que retéléchargée."""
    etag = f'"{hashlib.sha256(avatar.content).hexdigest()[:32]}"'
    headers = {"ETag": etag, "Cache-Control": "private, no-cache", "X-Content-Type-Options": "nosniff"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    return Response(avatar.content, media_type=avatar.content_type, headers=headers)


def _store(db: Session, user: User, raw: bytes, now: datetime) -> UserOut:
    if audit.count_recent(db, "avatar_change", now, timedelta(hours=1), subject=str(user.id)) >= CHANGES_PER_HOUR:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Trop de changements de photo, réessayez plus tard.")
    content = encode_avatar(raw)
    avatar = db.get(UserAvatar, user.id)
    if avatar is None:
        db.add(UserAvatar(user_id=user.id, content=content, content_type="image/webp", updated_at=now))
    else:
        avatar.content, avatar.content_type, avatar.updated_at = content, "image/webp", now
    user.avatar_version += 1
    audit.record(db, "avatar_change", now, user_id=user.id, subject=str(user.id))
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.put("/me/avatar", response_model=UserOut, dependencies=[Depends(require_csrf)])
async def put_avatar(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> UserOut:
    """Remplace la photo de profil. Corps de la requête : l'image brute (JPEG, PNG ou WebP, 2 Mo maximum)."""
    raw = await read_body(request, MAX_UPLOAD_BYTES)
    return await run_in_threadpool(_store, db, user, raw, now)


@router.get("/me/avatar")
def get_avatar(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    avatar = db.get(UserAvatar, user.id)
    if avatar is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucune photo de profil")
    return avatar_response(request, avatar)


@router.delete("/me/avatar", response_model=UserOut, dependencies=[Depends(require_csrf)])
def delete_avatar(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    avatar = db.get(UserAvatar, user.id)
    if avatar is not None:
        db.delete(avatar)
    user.avatar_version = 0
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)
