"""Images envoyées par les utilisateurs (règle 11 : contrôle des fichiers envoyés).

Le fichier envoyé n'est jamais conservé ni servi tel quel : le type est vérifié par signature (pas par extension
ni par en-tête), les images trop lourdes ou trop grandes sont refusées, puis l'image est décodée, redimensionnée
et réencodée en WebP. Métadonnées (EXIF, position GPS) et contenu actif sont écartés.

Appelé par routers/avatar.py (photo de profil, carré 256 px), routers/messagerie.py et routers/publications.py
(images des messages et des publications, 1600 px au plus sur le grand côté).
"""

import io

from fastapi import HTTPException, Request, status
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_PIXELS = 25_000_000  # au-delà, le décodage coûterait trop de mémoire (bombe de décompression)
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}  # ni GIF, ni SVG (le SVG peut contenir du script)
UNSUPPORTED = "Image illisible ou format non pris en charge (JPEG, PNG ou WebP)."
AVATAR_SIZE = 256
IMAGE_MAX_SIDE = 1600


async def read_body(request: Request, max_bytes: int) -> bytes:
    """Lit le corps de la requête en s'arrêtant dès que la taille maximale est dépassée."""
    too_big = f"Image trop lourde ({max_bytes // (1024 * 1024)} Mo maximum)."
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > max_bytes:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, too_big)
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > max_bytes:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, too_big)
        chunks.append(chunk)
    if size == 0:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Aucune image reçue.")
    return b"".join(chunks)


def _open(raw: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(raw))  # lit l'en-tête seulement : type et dimensions
    if image.format not in ALLOWED_FORMATS:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, UNSUPPORTED)
    if image.width * image.height > MAX_PIXELS:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Image trop grande (25 mégapixels maximum).")
    return ImageOps.exif_transpose(image)  # respecte l'orientation de l'appareil photo


def _webp(image: Image.Image, quality: int) -> bytes:
    out = io.BytesIO()
    image.save(out, "WEBP", quality=quality, method=4)  # aucun paramètre exif : rien n'est recopié
    return out.getvalue()


def encode_avatar(raw: bytes) -> bytes:
    """Nouvelle image WebP 256 x 256 (carré centré)."""
    try:
        image = ImageOps.fit(_open(raw).convert("RGBA"), (AVATAR_SIZE, AVATAR_SIZE), Image.Resampling.LANCZOS)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError) as exc:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, UNSUPPORTED) from exc
    return _webp(image, 85)


def encode_image(raw: bytes) -> tuple[bytes, int, int]:
    """Nouvelle image WebP aux proportions gardées (1600 px au plus). Renvoie (octets, largeur, hauteur)."""
    try:
        image = _open(raw)
        image = image.convert("RGBA" if image.mode in ("RGBA", "LA", "P") else "RGB")
        image.thumbnail((IMAGE_MAX_SIDE, IMAGE_MAX_SIDE), Image.Resampling.LANCZOS)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError) as exc:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, UNSUPPORTED) from exc
    return _webp(image, 82), image.width, image.height
