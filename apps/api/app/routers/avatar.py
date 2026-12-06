"""Photo de profil : envoi, lecture et suppression (règle 11 : contrôle des fichiers envoyés).

Le fichier envoyé n'est jamais conservé ni servi tel quel. Le serveur vérifie son type par signature (pas par
extension ni par en-tête), refuse les images trop lourdes ou trop grandes, puis la décode, la recadre en carré,
la redimensionne en 256 x 256 et la réencode en WebP : métadonnées (EXIF, position GPS) et contenu actif sont
écartés. La photo n'est lisible que par son propriétaire (voir docs/produit/notifications-progression.md).
"""

import hashlib
import io
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.orm import Session

from app import audit
from app.db import get_db
from app.deps import get_current_user, get_now, require_csrf
from app.models import User, UserAvatar
from app.schemas import UserOut

router = APIRouter(tags=["avatar"])

MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 Mo
MAX_PIXELS = 25_000_000  # au-delà, le décodage coûterait trop de mémoire (bombe de décompression)
SIZE = 256
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}  # ni GIF, ni SVG (le SVG peut contenir du script)
CHANGES_PER_HOUR = 10
UNSUPPORTED = "Image illisible ou format non pris en charge (JPEG, PNG ou WebP)."


async def _read_body(request: Request) -> bytes:
    """Lit le corps de la requête en s'arrêtant dès que la taille maximale est dépassée."""
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Image trop lourde (2 Mo maximum).")
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_UPLOAD_BYTES:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Image trop lourde (2 Mo maximum).")
        chunks.append(chunk)
    return b"".join(chunks)


def _encode(raw: bytes) -> bytes:
    """Décode l'image envoyée et renvoie une nouvelle image WebP 256 x 256 (carré centré)."""
    try:
        image = Image.open(io.BytesIO(raw))  # lit l'en-tête seulement : type et dimensions
        if image.format not in ALLOWED_FORMATS:
            raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, UNSUPPORTED)
        if image.width * image.height > MAX_PIXELS:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Image trop grande (25 mégapixels maximum).")
        image = ImageOps.exif_transpose(image)  # respecte l'orientation de l'appareil photo
        image = ImageOps.fit(image.convert("RGBA"), (SIZE, SIZE), Image.Resampling.LANCZOS)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError) as exc:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, UNSUPPORTED) from exc
    out = io.BytesIO()
    image.save(out, "WEBP", quality=85, method=4)  # aucun paramètre exif : rien n'est recopié
    return out.getvalue()


def _store(db: Session, user: User, raw: bytes, now: datetime) -> UserOut:
    if audit.count_recent(db, "avatar_change", now, timedelta(hours=1), subject=str(user.id)) >= CHANGES_PER_HOUR:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Trop de changements de photo, réessayez plus tard.")
    content = _encode(raw)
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
    raw = await _read_body(request)
    if not raw:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Aucune image reçue.")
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
    etag = f'"{hashlib.sha256(avatar.content).hexdigest()[:32]}"'
    # Photo privée : jamais mise en cache partagée, mais le navigateur la revalide (304) au lieu de la retélécharger.
    headers = {"ETag": etag, "Cache-Control": "private, no-cache", "X-Content-Type-Options": "nosniff"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    return Response(avatar.content, media_type=avatar.content_type, headers=headers)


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
