"""Phases C et E : réglages, fiches, entraînement, notes, vitrine, classement, compte, discussion, suivi."""

import re
from datetime import timedelta

from app.models import LabSession, Role
from tests.conftest import PASSWORD, login

NEW_PASSWORD = "nouveau-mot-de-passe-2026"


def _h(csrf):
    return {"X-CSRF-Token": csrf}


def test_preferences_and_unique_pseudo(client, make_user):
    make_user()
    make_user(email="autre@academy-demo.ci")
    csrf = login(client)
    body = {"pseudo": "awa_dev", "theme": "dark", "reminder_hour": 18, "leaderboard_opt_in": True}
    me = client.patch("/me/preferences", json=body, headers=_h(csrf)).json()
    assert me["pseudo"] == "awa_dev" and me["theme"] == "dark" and me["reminder_hour"] == 18
    assert client.patch("/me/preferences", json={"reminder_hour": -1}, headers=_h(csrf)).json()["reminder_hour"] is None
    assert client.patch("/me/preferences", json={"pseudo": "a b"}, headers=_h(csrf)).status_code == 422
    client.cookies.clear()
    csrf = login(client, "autre@academy-demo.ci")
    assert client.patch("/me/preferences", json={"pseudo": "AWA_DEV"}, headers=_h(csrf)).status_code == 409


def test_fiches_and_training(client, make_user):
    make_user()
    login(client)
    fiches = client.get("/fiches").json()
    assert fiches[0]["grade"] == 1 and fiches[0]["ouverte"] is True
    serie = client.get("/entrainement").json()
    assert len(serie["questions"]) == 10 and "contacts" in serie["modules"]
    assert all("reponse" not in q for q in serie["questions"])
    first = serie["questions"][0]["id"]
    result = client.post("/entrainement/corriger", json={"answers": {first: 0}}).json()
    assert len(result["results"]) == 1 and result["score"] in (0, 100)


def test_notes_are_private(client, make_user):
    make_user()
    make_user(email="autre@academy-demo.ci")
    csrf = login(client)
    note = client.post("/notes", json={"title": "ORM", "body": "## search_read"}, headers=_h(csrf)).json()
    updated = client.put(f"/notes/{note['id']}", json={"title": "ORM", "body": "maj"}, headers=_h(csrf)).json()
    assert updated["body"] == "maj" and len(client.get("/notes").json()) == 1
    client.cookies.clear()
    csrf = login(client, "autre@academy-demo.ci")
    assert client.get("/notes").json() == []
    assert client.delete(f"/notes/{note['id']}", headers=_h(csrf)).status_code == 404


def test_showcase_medal_and_leaderboard_privacy(client, make_user, db, clock):
    user = make_user()
    make_user(email="autre@academy-demo.ci", pseudo="discret")  # sans participation : invisible
    db.add(
        LabSession(
            user_id=user.id,
            lab_id="contacts-deb-1",
            odoo_version="19",
            status="stopped",
            claimed=True,
            name="lab_0000000001",
            created_at=clock.now,
            expires_at=clock.now + timedelta(hours=3),
            last_activity_at=clock.now,
            completed_at=clock.now + timedelta(minutes=20),  # SLA de 40 min : or
        )
    )
    db.commit()
    csrf = login(client)
    vitrine = client.get("/vitrine").json()
    assert vitrine["medailles"][0]["metal"] == "or" and vitrine["points"] == 200
    assert next(t for t in vitrine["trophees"] if t["code"] == "premier-lab")["obtenu"] is True

    assert client.get("/classement").json()["lignes"] == []
    client.patch("/me/preferences", json={"pseudo": "awa", "leaderboard_opt_in": True}, headers=_h(csrf))
    board = client.get("/classement").json()
    assert board["lignes"] == [{"pseudo": "awa", "points": 200, "moi": True, "rang": 1}]
    assert "email" not in str(board) and "Awa" not in str(board)


def test_password_change_and_reset_by_email(client, make_user, monkeypatch):
    make_user()
    sent = []
    monkeypatch.setattr("app.routers.compte.send_mail", lambda settings, to, subject, text: sent.append(text))
    csrf = login(client)
    wrong = {"current_password": "faux", "new_password": NEW_PASSWORD}
    assert client.post("/me/mot-de-passe", json=wrong, headers=_h(csrf)).status_code == 400
    ok = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    assert client.post("/me/mot-de-passe", json=ok, headers=_h(csrf)).status_code == 204
    assert client.post("/auth/refresh", headers=_h(csrf)).status_code == 401  # sessions révoquées
    client.cookies.clear()

    unknown = client.post("/auth/mot-de-passe-oublie", json={"email": "inconnu@academy-demo.ci"})
    known = client.post("/auth/mot-de-passe-oublie", json={"email": "awa@academy-demo.ci"})
    assert unknown.json() == known.json() and len(sent) == 1  # même réponse, un seul e-mail
    token = re.search(r"jeton=(\S+)", sent[0]).group(1)
    assert client.post("/auth/reinitialiser", json={"token": token, "new_password": PASSWORD}).status_code == 204
    assert client.post("/auth/reinitialiser", json={"token": token, "new_password": PASSWORD}).status_code == 400
    login(client)  # l'ancien mot de passe fonctionne de nouveau


def test_reset_link_expires(client, make_user, monkeypatch, clock):
    make_user()
    sent = []
    monkeypatch.setattr("app.routers.compte.send_mail", lambda settings, to, subject, text: sent.append(text))
    client.post("/auth/mot-de-passe-oublie", json={"email": "awa@academy-demo.ci"})
    clock.advance(minutes=31)
    token = re.search(r"jeton=(\S+)", sent[0]).group(1)
    assert client.post("/auth/reinitialiser", json={"token": token, "new_password": NEW_PASSWORD}).status_code == 400


def test_chat_rooms_rate_limit_and_moderation(client, make_user, db):
    make_user()
    make_user(email="mentor@academy-demo.ci", role=Role.MENTOR)
    csrf = login(client)
    assert client.get("/chat/1").status_code == 403  # grade 1 pas encore obtenu
    for i in range(10):
        assert client.post("/chat/0", json={"body": f"message {i}"}, headers=_h(csrf)).status_code == 201
    assert client.post("/chat/0", json={"body": "de trop"}, headers=_h(csrf)).status_code == 429
    message_id = client.get("/chat/0").json()["messages"][0]["id"]
    assert client.post(f"/chat/messages/{message_id}/masquer", headers=_h(csrf)).status_code == 403

    client.cookies.clear()
    csrf = login(client, "mentor@academy-demo.ci")
    assert client.post(f"/chat/messages/{message_id}/masquer", headers=_h(csrf)).json()["masque"] is True
    client.cookies.clear()
    login(client)
    assert all(m["id"] != message_id for m in client.get("/chat/0").json()["messages"])


def test_tracking_is_staff_only(client, make_user):
    make_user()
    make_user(email="formateur@academy-demo.ci", role=Role.FORMATEUR)
    login(client)
    assert client.get("/admin/suivi").status_code == 403
    client.cookies.clear()
    login(client, "formateur@academy-demo.ci")
    suivi = client.get("/admin/suivi").json()
    assert suivi["totaux"]["apprenants"] == 1 and suivi["apprenants"][0]["email"] == "awa@academy-demo.ci"
