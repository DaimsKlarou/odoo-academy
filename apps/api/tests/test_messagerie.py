"""Communauté : profils publics, connexions, blocages, messages privés, notifications, images, groupes et cartes.

Parcours vérifiés avec les droits réels : deux apprenants (Awa, Bob) et un mentor (équipe pédagogique).
"""

from datetime import timedelta

from app import rappels
from app.models import ConversationMember, Notification, Role
from tests.conftest import login
from tests.test_avatar import _h, _image

AWA, BOB, MENTOR = "awa@academy-demo.ci", "bob@academy-demo.ci", "mentor@academy-demo.ci"


def _as(client, email: str) -> str:
    client.cookies.clear()
    return login(client, email)


def _people(make_user):
    make_user(email=AWA, pseudo="awa_x", bio="Consultante achats")
    make_user(email=BOB, pseudo="bob")
    make_user(email=MENTOR, role=Role.MENTOR, pseudo="mentor1")


def _connect(client) -> int:
    """Awa invite Bob, Bob accepte ; renvoie l'identifiant de leur conversation privée (Awa reconnectée)."""
    csrf = _as(client, AWA)
    link = client.post("/connexions", json={"pseudo": "bob", "message": "On révise ensemble ?"}, headers=_h(csrf))
    assert link.status_code == 201
    csrf = _as(client, BOB)
    assert client.post(f"/connexions/{link.json()['id']}/accepter", headers=_h(csrf)).status_code == 200
    csrf = _as(client, AWA)
    return client.post("/messagerie/prive", json={"pseudo": "bob"}, headers=_h(csrf)).json()["id"]


def test_profile_shows_pseudo_avatar_grade_bio_but_never_name_or_email(client, make_user):
    _people(make_user)
    make_user(email="sans@academy-demo.ci")  # pas de pseudo : introuvable
    _as(client, BOB)
    profile = client.get("/membres/AWA_X").json()  # pseudo insensible à la casse
    assert profile["pseudo"] == "awa_x" and profile["bio"] == "Consultante achats"
    assert profile["grade_titre"] == "Étudiant" and profile["relation"] == {"etat": "aucune"}
    assert "vitrine" in profile and "email" not in profile and "display_name" not in profile
    assert "Awa" not in str(profile)  # le nom réel n'apparaît nulle part
    assert [m["pseudo"] for m in client.get("/membres?q=aw").json()] == ["awa_x"]
    assert client.get("/membres/inconnu").status_code == 404
    assert client.get("/membres/awa_x/avatar").status_code == 404  # pas de photo
    client.cookies.clear()
    assert client.get("/membres/awa_x").status_code == 401  # réservé aux membres connectés


def test_connection_request_accept_and_private_messages(client, make_user, db):
    _people(make_user)
    conv = _connect(client)
    # Bob a reçu la demande, Awa l'acceptation.
    db.expire_all()
    kinds = {n.kind for n in db.query(Notification).all()}
    assert {"connexion_demande", "connexion_acceptee"} <= kinds
    assert client.get("/membres/bob").json()["relation"]["etat"] == "connecte"

    csrf = _as(client, AWA)
    url = f"/messagerie/conversations/{conv}"
    for text in ("Salut Bob 👋", "Tu as fini le TP1 ?"):
        assert client.post(f"{url}/messages", json={"body": text}, headers=_h(csrf)).status_code == 201

    csrf = _as(client, BOB)
    assert client.get("/messagerie/non-lus").json() == {"messages": 2, "demandes": 0}
    notes = [n for n in client.get("/me/notifications").json()["items"] if n["kind"] == "message"]
    assert len(notes) == 1 and notes[0]["payload"]["nombre"] == 2  # une seule notification, mise à jour
    assert notes[0]["payload"]["auteur"] == "awa_x"
    data = client.get(url).json()
    assert (
        data["conversation"]["titre"] == "awa_x" and [m["body"] for m in data["messages"]][-1] == "Tu as fini le TP1 ?"
    )
    last = data["messages"][-1]["id"]
    assert client.post(f"{url}/lu", json={"message_id": last}, headers=_h(csrf)).status_code == 200
    assert client.get("/messagerie/non-lus").json()["messages"] == 0
    assert client.get("/me/notifications").json()["unread"] == 1  # reste la demande de connexion
    reply = client.post(f"{url}/messages", json={"body": "Oui !", "reply_to": last}, headers=_h(csrf)).json()
    assert (
        client.post(f"/messagerie/messages/{last}/reactions", json={"emoji": "👍"}, headers=_h(csrf)).status_code == 200
    )

    _as(client, AWA)
    data = client.get(url).json()
    assert data["conversation"]["lu_par_autre"] == reply["id"]  # « vu » : Bob a lu jusqu'à sa réponse
    assert data["messages"][-1]["reponse"]["extrait"] == "Tu as fini le TP1 ?"
    assert data["messages"][-2]["reactions"] == [{"emoji": "👍", "n": 1, "moi": False}]


def test_private_messages_need_an_accepted_connection(client, make_user):
    _people(make_user)
    csrf = _as(client, AWA)
    assert client.post("/messagerie/prive", json={"pseudo": "bob"}, headers=_h(csrf)).status_code == 403
    link = client.post("/connexions", json={"pseudo": "bob"}, headers=_h(csrf)).json()
    assert client.post("/connexions", json={"pseudo": "bob"}, headers=_h(csrf)).status_code == 409  # déjà envoyée
    csrf = _as(client, BOB)
    assert client.post(f"/connexions/{link['id']}/refuser", headers=_h(csrf)).status_code == 200
    csrf = _as(client, AWA)
    assert client.post("/connexions", json={"pseudo": "bob"}, headers=_h(csrf)).status_code == 429  # refus récent
    assert client.post("/messagerie/prive", json={"pseudo": "bob"}, headers=_h(csrf)).status_code == 403


def test_a_pseudo_is_required_and_refusing_all_requests_is_respected(client, make_user):
    make_user(email=AWA)  # pas de pseudo
    make_user(email=BOB, pseudo="bob", accepts_connections=False)
    csrf = _as(client, AWA)
    assert client.post("/connexions", json={"pseudo": "bob"}, headers=_h(csrf)).status_code == 409
    client.patch("/me/preferences", json={"pseudo": "awa_x", "bio": "  Hello  "}, headers=_h(csrf))
    assert client.get("/me").json()["bio"] == "Hello"
    assert client.post("/connexions", json={"pseudo": "bob"}, headers=_h(csrf)).status_code == 403


def test_blocking_hides_profile_and_stops_the_conversation(client, make_user):
    _people(make_user)
    conv = _connect(client)
    csrf = _as(client, BOB)
    assert client.post("/connexions/bloques", json={"pseudo": "awa_x"}, headers=_h(csrf)).status_code == 200
    csrf = _as(client, AWA)
    assert client.get("/membres/bob").status_code == 404
    url = f"/messagerie/conversations/{conv}/messages"
    assert client.post(url, json={"body": "allo ?"}, headers=_h(csrf)).status_code == 403
    assert client.post("/connexions", json={"pseudo": "bob"}, headers=_h(csrf)).status_code == 404
    assert all(c["type"] != "prive" for c in client.get("/messagerie/conversations").json())


def test_conversations_are_private_to_their_members(client, make_user):
    _people(make_user)
    make_user(email="eve@academy-demo.ci", pseudo="eve")
    conv = _connect(client)
    csrf = _as(client, "eve@academy-demo.ci")
    assert client.get(f"/messagerie/conversations/{conv}").status_code == 404
    url = f"/messagerie/conversations/{conv}/messages"
    assert client.post(url, json={"body": "intrus"}, headers=_h(csrf)).status_code == 404


def test_images_are_reencoded_and_only_readable_by_the_conversation(client, make_user):
    _people(make_user)
    make_user(email="eve@academy-demo.ci", pseudo="eve")
    conv = _connect(client)
    csrf = _as(client, AWA)
    headers = _h(csrf, **{"Content-Type": "image/jpeg"})
    media = client.post("/medias?usage=message", content=_image("JPEG", size=(3000, 1000)), headers=headers).json()
    assert (media["largeur"], media["hauteur"]) == (1600, 533)  # proportions gardées, 1600 px au plus
    url = f"/messagerie/conversations/{conv}/messages"
    assert client.post(url, json={"image_id": media["id"]}, headers=_h(csrf)).status_code == 201
    assert client.post(url, json={"image_id": media["id"]}, headers=_h(csrf)).status_code == 404  # déjà utilisée
    bad = client.post("/medias?usage=message", content=b"<svg/>", headers=_h(csrf, **{"Content-Type": "image/svg"}))
    assert bad.status_code == 415

    _as(client, BOB)
    image = client.get(f"/medias/{media['id']}")
    assert image.status_code == 200 and image.headers["content-type"] == "image/webp"
    _as(client, "eve@academy-demo.ci")
    assert client.get(f"/medias/{media['id']}").status_code == 404


def test_an_unread_private_message_sends_one_email_after_15_minutes(
    client, make_user, db, clock, settings, monkeypatch
):
    _people(make_user)
    conv = _connect(client)
    csrf = _as(client, AWA)
    client.post(f"/messagerie/conversations/{conv}/messages", json={"body": "secret"}, headers=_h(csrf))
    sent = []
    monkeypatch.setattr(rappels, "send_mail", lambda s, to, subject, text: sent.append((to, subject, text)))
    assert rappels.send_message_emails(db, settings, clock.now + timedelta(minutes=5)) == 0
    assert rappels.send_message_emails(db, settings, clock.now + timedelta(minutes=16)) == 1
    to, subject, text = sent[0]
    assert to == BOB and "awa_x" in subject and "secret" not in text  # jamais le contenu dans l'e-mail
    assert rappels.send_message_emails(db, settings, clock.now + timedelta(minutes=30)) == 0  # un par jour
    member = db.query(ConversationMember).filter_by(conversation_id=conv).all()
    assert any(m.emailed_at is not None for m in member)


def test_only_staff_create_groups_and_publish_cards(client, make_user, db):
    _people(make_user)
    csrf = _as(client, AWA)
    body = {"titre": "Challenge achats", "categorie": "challenge", "annonce": True, "membres": ["awa_x", "bob"]}
    assert client.post("/messagerie/groupes", json=body, headers=_h(csrf)).status_code == 403

    csrf = _as(client, MENTOR)
    group = client.post("/messagerie/groupes", json=body, headers=_h(csrf)).json()
    assert group["ajoutes"] == 2
    url = f"/messagerie/conversations/{group['id']}"
    card = {
        "type": "challenge",
        "titre": "Cycle achat en 30 min",
        "description": "Chrono !",
        "lien": "https://odoo.com",
    }
    assert client.post(f"{url}/messages", json={"carte": card}, headers=_h(csrf)).status_code == 201

    csrf = _as(client, BOB)
    assert client.post(f"{url}/messages", json={"body": "moi"}, headers=_h(csrf)).status_code == 403  # annonces
    assert client.post(f"{url}/messages", json={"carte": card}, headers=_h(csrf)).status_code == 403
    message = client.get(url).json()["messages"][0]
    assert message["carte"]["titre"] == "Cycle achat en 30 min" and message["carte"]["participants"] == 0
    assert client.post(f"/messagerie/messages/{message['id']}/participer", headers=_h(csrf)).json()["moi_participe"]
    assert client.get(url).json()["messages"][0]["carte"]["participants"] == 1
    kinds = [n["kind"] for n in client.get("/me/notifications").json()["items"]]
    assert kinds.count("groupe") == 1 and kinds.count("carte") == 1
    assert client.put(f"{url}/fond", json={"fond": "aurore"}, headers=_h(csrf)).json()["fond"] == "aurore"
    assert client.put(f"{url}/fond", json={"fond": "url(x)"}, headers=_h(csrf)).status_code == 422
    assert client.delete(f"/messagerie/groupes/{group['id']}/membres/bob", headers=_h(csrf)).status_code == 200
    assert client.get(url).status_code == 404  # Bob a quitté le groupe
