"""Publications (blog) : brouillon et publication, fil et filtres, images, réactions, commentaires, modération."""

from app.models import Notification
from tests.test_avatar import _h, _image
from tests.test_espace import _doc
from tests.test_messagerie import AWA, BOB, MENTOR, _as, _connect, _people


def _para(text):
    return {"type": "paragraph", "content": [{"type": "text", "text": text}]}


def _publish(client, csrf, titre="Astuce : bons de commande groupés", publier=True, **extra) -> str:
    body = {
        "titre": titre,
        "content": _doc(
            {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "Contexte"}]},
            _para("Regroupez les demandes de prix par fournisseur pour gagner du temps."),
        ),
        "module": "achats",
        "type": "astuce",
        "publier": publier,
        **extra,
    }
    response = client.post("/publications", json=body, headers=_h(csrf))
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_draft_is_private_then_published_in_the_feed(client, make_user):
    _people(make_user)
    csrf = _as(client, AWA)
    post = _publish(client, csrf, publier=False)
    assert client.get("/publications?filtre=miennes").json()["items"][0]["publiee"] is False
    _as(client, BOB)
    assert client.get(f"/publications/{post}").status_code == 404  # brouillon : invisible des autres
    assert client.get("/publications").json()["items"] == []

    csrf = _as(client, AWA)
    assert client.put(f"/publications/{post}", json={"publier": True}, headers=_h(csrf)).status_code == 200
    _as(client, BOB)
    feed = client.get("/publications?module=achats").json()["items"]
    assert [p["titre"] for p in feed] == ["Astuce : bons de commande groupés"]
    assert feed[0]["auteur"]["pseudo"] == "awa_x" and "Regroupez les demandes" in feed[0]["extrait"]
    assert client.get("/publications?q=fournisseur").json()["items"][0]["id"] == post
    assert client.get("/publications?module=ventes").json()["items"] == []
    full = client.get(f"/publications/{post}").json()
    assert full["content"]["content"][0]["type"] == "heading"
    csrf = _as(client, BOB)
    assert client.put(f"/publications/{post}", json={"titre": "piraté"}, headers=_h(csrf)).status_code == 404
    assert client.delete(f"/publications/{post}", headers=_h(csrf)).status_code == 404


def test_content_is_validated_and_only_platform_images_are_allowed(client, make_user):
    _people(make_user)
    csrf = _as(client, AWA)
    evil = {"type": "image", "attrs": {"src": "https://evil.example/x.png"}}
    body = {"titre": "Image externe", "content": _doc(evil), "publier": True}
    assert client.post("/publications", json=body, headers=_h(csrf)).status_code == 422
    link = {"type": "text", "text": "clic", "marks": [{"type": "link", "attrs": {"href": "javascript:alert(1)"}}]}
    body = {"titre": "Lien piégé", "content": _doc({"type": "paragraph", "content": [link]})}
    assert client.post("/publications", json=body, headers=_h(csrf)).status_code == 422

    headers = _h(csrf, **{"Content-Type": "image/png"})
    media = client.post("/medias?usage=publication", content=_image("PNG"), headers=headers).json()
    image = {"type": "image", "attrs": {"src": f"/backend/medias/{media['id']}", "alt": "Écran"}}
    post = _publish(client, csrf, content=_doc(_para("Voici l'écran :"), image), couverture_id=media["id"])
    _as(client, BOB)
    assert client.get(f"/publications/{post}").json()["couverture"] == media["id"]
    assert client.get(f"/medias/{media['id']}").status_code == 200  # image d'une publication publiée


def test_reactions_bookmarks_and_grouped_notifications(client, make_user, db):
    _people(make_user)
    make_user(email="eve@academy-demo.ci", pseudo="eve")
    csrf = _as(client, AWA)
    post = _publish(client, csrf)
    for email in (BOB, "eve@academy-demo.ci"):
        csrf = _as(client, email)
        assert client.post(f"/publications/{post}/reactions", json={"emoji": "👏"}, headers=_h(csrf)).json() == {
            "ma_reaction": "👏"
        }
    assert client.post(f"/publications/{post}/reactions", json={"emoji": "👏"}, headers=_h(csrf)).json() == {
        "ma_reaction": None
    }  # la même réaction l'enlève
    assert client.post(f"/publications/{post}/reactions", json={"emoji": "abc"}, headers=_h(csrf)).status_code == 422
    assert client.post(f"/publications/{post}/enregistrer", headers=_h(csrf)).json()["enregistree"] is True
    assert [p["id"] for p in client.get("/publications?filtre=enregistrees").json()["items"]] == [post]

    db.expire_all()
    reactions = db.query(Notification).filter_by(kind="reaction").all()
    assert len(reactions) == 1 and reactions[0].payload["nombre"] == 2  # une notification, mise à jour


def test_comments_replies_mentions_and_moderation(client, make_user, db):
    _people(make_user)
    make_user(email="eve@academy-demo.ci", pseudo="eve")
    csrf = _as(client, AWA)
    post = _publish(client, csrf)
    url = f"/publications/{post}/commentaires"

    csrf = _as(client, BOB)
    first = client.post(url, json={"body": "Merci ! @eve regarde ça"}, headers=_h(csrf)).json()
    csrf = _as(client, AWA)
    reply = client.post(url, json={"body": "Avec plaisir", "parent_id": first["id"]}, headers=_h(csrf)).json()
    csrf = _as(client, "eve@academy-demo.ci")
    deep = client.post(url, json={"body": "Moi aussi", "parent_id": reply["id"]}, headers=_h(csrf)).json()
    assert deep["parent_id"] == first["id"]  # un seul niveau de réponses

    db.expire_all()
    by_kind = {}
    for n in db.query(Notification).all():
        by_kind.setdefault(n.kind, []).append(n)
    assert len(by_kind["commentaire"]) == 2  # Awa : le commentaire de Bob et celui d'Eve
    assert len(by_kind["reponse"]) == 1  # Bob ; Awa, autrice, a déjà eu « commentaire » : pas de doublon
    assert len(by_kind["mention"]) == 1 and by_kind["mention"][0].payload["publication_id"] == post

    csrf = _as(client, BOB)
    assert client.post(f"/commentaires/{first['id']}/masquer", headers=_h(csrf)).status_code == 403
    assert client.delete(f"/commentaires/{reply['id']}", headers=_h(csrf)).status_code == 403
    assert client.post(f"/commentaires/{reply['id']}/signaler", json={"motif": "hors sujet"}, headers=_h(csrf)).json()
    csrf = _as(client, MENTOR)
    assert client.post(f"/commentaires/{first['id']}/masquer", headers=_h(csrf)).json()["masque"] is True
    assert client.post(f"/publications/{post}/masquer", headers=_h(csrf)).json()["masquee"] is True
    _as(client, "eve@academy-demo.ci")
    assert client.get(f"/publications/{post}").status_code == 404  # masquée par l'équipe
    _as(client, AWA)
    assert all(c["id"] != first["id"] for c in client.get(url).json())  # l'auteur ne voit plus le commentaire masqué


def test_connections_filter_and_author_profile(client, make_user):
    _people(make_user)
    _connect(client)
    csrf = _as(client, BOB)
    _publish(client, csrf, titre="Retour d'expérience : mon premier lab")
    _as(client, AWA)
    assert len(client.get("/publications?filtre=connexions").json()["items"]) == 1
    assert len(client.get("/publications?auteur=bob").json()["items"]) == 1
    assert client.get("/membres/bob").json()["publications"] == 1
