"""Photo de profil : contrôle du fichier envoyé, confidentialité, droits d'un apprenant (pas seulement d'un admin)."""

import io

from PIL import Image

from app.models import UserAvatar
from tests.conftest import login

PNG_HEADERS = {"Content-Type": "image/png"}


def _h(csrf, **extra):
    return {"X-CSRF-Token": csrf, **extra}


def _image(fmt: str = "PNG", size=(640, 480), color=(200, 60, 40), **save_args) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, fmt, **save_args)
    return out.getvalue()


def _put(client, csrf, content: bytes, content_type: str = "image/png"):
    return client.put("/me/avatar", content=content, headers=_h(csrf, **{"Content-Type": content_type}))


def test_png_is_reencoded_as_a_square_webp(client, make_user, db):
    user = make_user()  # apprenant : les droits d'un apprenant suffisent
    csrf = login(client)
    assert client.get("/me/avatar").status_code == 404  # pas encore de photo
    assert client.get("/me").json()["avatar_version"] == 0

    response = _put(client, csrf, _image(size=(640, 480)))
    assert response.status_code == 200, response.text
    assert response.json()["avatar_version"] == 1

    photo = client.get("/me/avatar")
    assert photo.status_code == 200 and photo.headers["content-type"] == "image/webp"
    assert photo.headers["cache-control"] == "private, no-cache"
    assert photo.headers["x-content-type-options"] == "nosniff"
    stored = Image.open(io.BytesIO(photo.content))
    assert stored.format == "WEBP" and stored.size == (256, 256)
    # Le navigateur revalide au lieu de retélécharger.
    assert client.get("/me/avatar", headers={"If-None-Match": photo.headers["etag"]}).status_code == 304

    # Une deuxième photo remplace la première et change le numéro de version (cache du navigateur).
    assert _put(client, csrf, _image("JPEG", size=(300, 900))).json()["avatar_version"] == 2
    db.expire_all()
    assert db.query(UserAvatar).filter_by(user_id=user.id).count() == 1
    assert client.get("/me").json()["avatar_version"] == 2


def test_metadata_of_the_original_is_never_kept(client, make_user):
    make_user()
    csrf = login(client)
    exif = Image.Exif()
    exif[0x010E] = "description-secrete-gps"  # ImageDescription
    exif[0x0112] = 6  # orientation : doit être appliquée, pas recopiée
    original = _image("JPEG", size=(400, 200), exif=exif.tobytes())
    assert b"description-secrete-gps" in original

    assert _put(client, csrf, original, "image/jpeg").status_code == 200
    content = client.get("/me/avatar").content
    assert b"description-secrete-gps" not in content and b"Exif" not in content
    assert dict(Image.open(io.BytesIO(content)).getexif()) == {}


def test_formats_are_checked_by_signature_not_by_name_or_header(client, make_user):
    make_user()
    csrf = login(client)
    cases = {
        "exécutable déguisé en png": b"MZ\x90\x00\x03\x00\x00\x00" + b"\x00" * 200,
        "gif": _image("GIF", size=(32, 32)),
        "svg avec script": b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        "png tronqué": _image("PNG")[:80],
        "texte": b"pas une image",
    }
    for name, content in cases.items():
        response = _put(client, csrf, content, "image/png")  # l'en-tête annonce un png, le contenu dit autre chose
        assert response.status_code == 415, name
    assert client.get("/me").json()["avatar_version"] == 0  # rien n'a été enregistré
    assert _put(client, csrf, b"").status_code == 400


def test_too_heavy_or_too_large_images_are_refused(client, make_user):
    make_user()
    csrf = login(client)
    heavy = _image("BMP", size=(900, 900))  # ~2,4 Mo : dépasse la limite de 2 Mo
    assert len(heavy) > 2 * 1024 * 1024
    assert _put(client, csrf, heavy).status_code == 413
    huge = _image("PNG", size=(6000, 5000), color=(10, 10, 10))  # léger en octets, 30 mégapixels à décoder
    assert len(huge) < 2 * 1024 * 1024
    assert _put(client, csrf, huge).status_code == 413
    assert client.get("/me").json()["avatar_version"] == 0


def test_login_and_csrf_are_required(client, make_user):
    make_user()
    image = _image()
    # Sans session : la lecture est refusée (401) ; les écritures le sont déjà par le contrôle CSRF, qui passe avant.
    assert client.get("/me/avatar").status_code == 401
    assert client.put("/me/avatar", content=image).status_code in (401, 403)
    assert client.delete("/me/avatar").status_code in (401, 403)
    login(client)
    assert client.put("/me/avatar", content=image, headers=PNG_HEADERS).status_code == 403  # sans jeton CSRF
    assert client.delete("/me/avatar").status_code == 403


def test_a_photo_is_only_readable_by_its_owner(client, make_user):
    make_user()
    make_user(email="koffi@academy-demo.ci")
    csrf = login(client)
    assert _put(client, csrf, _image()).status_code == 200
    assert client.get("/me/avatar").status_code == 200

    client.cookies.clear()
    login(client, "koffi@academy-demo.ci")
    assert client.get("/me/avatar").status_code == 404  # ni la photo ni l'existence de celle d'Awa
    assert client.get("/me").json()["avatar_version"] == 0


def test_deleting_the_photo_restores_the_initials(client, make_user, db):
    user = make_user()
    csrf = login(client)
    _put(client, csrf, _image())
    response = client.delete("/me/avatar", headers=_h(csrf))
    assert response.status_code == 200 and response.json()["avatar_version"] == 0
    assert client.get("/me/avatar").status_code == 404
    db.expire_all()
    assert db.get(UserAvatar, user.id) is None
    # Supprimer quand il n'y a rien reste sans erreur.
    assert client.delete("/me/avatar", headers=_h(csrf)).status_code == 200


def test_changes_are_rate_limited(client, make_user, clock):
    make_user()
    csrf = login(client)
    image = _image(size=(64, 64))
    for _ in range(10):
        assert _put(client, csrf, image).status_code == 200
    assert _put(client, csrf, image).status_code == 429
    clock.advance(hours=1, minutes=1)  # la session a expiré entre-temps : on se reconnecte
    csrf = login(client)
    assert _put(client, csrf, image).status_code == 200
