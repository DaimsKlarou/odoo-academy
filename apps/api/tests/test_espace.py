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


def test_notes_taken_in_a_lesson_keep_their_slide(client, make_user):
    make_user()
    csrf = login(client)
    client.post("/notes", json={"title": "Libre", "body": "x"}, headers=_h(csrf))
    for slide in (3, 1):
        payload = {"title": "POS", "body": f"diapo {slide}", "lesson_id": "pos-01", "slide": slide}
        assert client.post("/notes", json=payload, headers=_h(csrf)).status_code == 201
    notes = client.get("/notes", params={"lecon": "pos-01"}).json()
    assert [n["slide"] for n in notes] == [1, 3] and all(n["lesson_id"] == "pos-01" for n in notes)
    assert len(client.get("/notes").json()) == 3
    bad = {"title": "x", "lesson_id": "../etc", "slide": 1}
    assert client.post("/notes", json=bad, headers=_h(csrf)).status_code == 422


def test_lesson_panel_gets_rich_notes_with_their_tasks(client, make_user):
    make_user()
    csrf = login(client)
    doc = {
        "type": "doc",
        "content": [
            {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "Plafond"}]},
            {"type": "paragraph", "content": [{"type": "text", "text": "Bloquant", "marks": [{"type": "bold"}]}]},
            {
                "type": "taskList",
                "content": [
                    {
                        "type": "taskItem",
                        "attrs": {"checked": False},
                        "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Tester en vendeur"}]}],
                    }
                ],
            },
        ],
    }
    payload = {"title": "Ventes", "content": doc, "lesson_id": "ventes-03", "slide": 3}
    created = client.post("/notes", json=payload, headers=_h(csrf))
    assert created.status_code == 201
    [note] = client.get("/notes", params={"lecon": "ventes-03"}).json()
    assert note["blocs"] and note["content"]["content"][0]["type"] == "heading" and note["slide"] == 3
    assert "**Bloquant**" in note["body"]  # export Markdown tenu à jour
    assert [t["text"] for t in client.get("/notes/taches").json()] == ["Tester en vendeur"]


def _doc(*blocks):
    return {"type": "doc", "content": list(blocks)}


def _task(text, checked=False, date=None, tid=None):
    inline = [{"type": "text", "text": text}]
    if date:
        inline.append({"type": "dateChip", "attrs": {"date": date, "remind": True}})
    attrs = {"checked": checked} | ({"tid": tid} if tid else {})
    return {"type": "taskItem", "attrs": attrs, "content": [{"type": "paragraph", "content": inline}]}


def test_block_notes_tasks_pages_and_safety(client, make_user, clock):
    make_user()
    csrf = login(client)
    tomorrow = (clock.now + timedelta(days=1)).isoformat()
    doc = _doc(
        {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "Révisions"}]},
        {"type": "taskList", "content": [_task("Relire le cours achats", date=tomorrow), _task("Lab", checked=True)]},
        {"type": "chartBlock", "attrs": {"kind": "bar", "title": "Scores", "rows": [{"label": "Achats", "value": 80}]}},
    )
    page = client.post("/notes", json={"title": "Plan", "icon": "📚", "content": doc}, headers=_h(csrf)).json()
    assert "## Révisions" in page["body"] and "- [ ] Relire le cours achats" in page["body"]
    tasks = client.get("/notes/taches").json()
    assert [t["text"] for t in tasks] == ["Relire le cours achats"]
    assert tasks[0]["due_at"] and tasks[0]["note_icon"] == "📚"

    # Cocher depuis « Mes tâches » coche aussi la case dans la page.
    assert client.post(f"/notes/taches/{tasks[0]['id']}", json={"done": True}, headers=_h(csrf)).status_code == 200
    assert client.get("/notes/taches").json() == []
    assert "- [x] Relire le cours achats" in client.get(f"/notes/{page['id']}").json()["body"]
    listed = client.get("/notes?complet=true").json()
    assert listed[0]["blocs"] is True and "## Révisions" in listed[0]["body"]

    # Sous-pages : trois niveaux au plus, pas de boucle ; la suppression emporte les sous-pages.
    child = client.post("/notes", json={"title": "Sous", "parent_id": page["id"]}, headers=_h(csrf)).json()
    grand = client.post("/notes", json={"title": "Sous-sous", "parent_id": child["id"]}, headers=_h(csrf)).json()
    too_deep = client.post("/notes", json={"title": "x", "parent_id": grand["id"]}, headers=_h(csrf))
    assert too_deep.status_code == 409
    loop = client.put(f"/notes/{page['id']}", json={"title": "Plan", "parent_id": grand["id"]}, headers=_h(csrf))
    assert loop.status_code == 409
    assert client.delete(f"/notes/{page['id']}", headers=_h(csrf)).status_code == 204
    assert client.get("/notes").json() == []

    # Liste blanche : bloc inconnu et lien javascript: refusés.
    bad_link = _doc(
        {
            "type": "paragraph",
            "content": [
                {"type": "text", "text": "x", "marks": [{"type": "link", "attrs": {"href": "javascript:alert(1)"}}]}
            ],
        }
    )
    for bad in (_doc({"type": "iframe"}), bad_link):
        assert client.post("/notes", json={"title": "x", "content": bad}, headers=_h(csrf)).status_code == 422


def test_task_reminder_once_at_due_time(app, client, make_user, db, clock, monkeypatch):
    from app.models import Notification
    from app.rappels import send_task_reminders

    sent = []
    monkeypatch.setattr("app.rappels.send_mail", lambda settings, to, subject, text: sent.append(subject))
    make_user()
    csrf = login(client)
    soon = (clock.now + timedelta(hours=2)).isoformat()
    past = (clock.now - timedelta(hours=1)).isoformat()
    doc = _doc({"type": "taskList", "content": [_task("Appeler le client", date=soon), _task("Ancienne", date=past)]})
    client.post("/notes", json={"title": "Suivi", "content": doc}, headers=_h(csrf))
    settings = app.state.settings
    assert send_task_reminders(db, settings, clock.now) == 0  # pas encore l'heure ; l'échéance passée est ignorée
    clock.advance(hours=2)
    assert send_task_reminders(db, settings, clock.now) == 1 and sent == ["Kairos Académie : rappel de tâche"]
    assert send_task_reminders(db, settings, clock.now) == 0  # une seule fois
    assert db.query(Notification).filter_by(kind="tache").count() == 1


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


def test_grade_groups_rate_limit_and_moderation(client, make_user, db):
    from tests.test_notifications import grade_room

    make_user(pseudo="awa_x")
    make_user(email="mentor@academy-demo.ci", role=Role.MENTOR, pseudo="mentor1")
    csrf = login(client)
    room0, room1 = grade_room(client, 0), grade_room(client, 1)
    assert client.get(f"/messagerie/conversations/{room1}").status_code == 403  # grade 1 pas encore obtenu
    url = f"/messagerie/conversations/{room0}"
    for i in range(20):
        assert client.post(f"{url}/messages", json={"body": f"message {i}"}, headers=_h(csrf)).status_code == 201
    assert client.post(f"{url}/messages", json={"body": "de trop"}, headers=_h(csrf)).status_code == 429
    message_id = client.get(url).json()["messages"][0]["id"]
    assert client.post(f"/messagerie/messages/{message_id}/masquer", headers=_h(csrf)).status_code == 403

    client.cookies.clear()
    csrf = login(client, "mentor@academy-demo.ci")
    assert client.post(f"/messagerie/messages/{message_id}/masquer", headers=_h(csrf)).json()["masque"] is True
    client.cookies.clear()
    login(client)
    assert all(m["id"] != message_id for m in client.get(url).json()["messages"])


def test_tracking_is_staff_only(client, make_user):
    make_user()
    make_user(email="formateur@academy-demo.ci", role=Role.FORMATEUR)
    login(client)
    assert client.get("/admin/suivi").status_code == 403
    client.cookies.clear()
    login(client, "formateur@academy-demo.ci")
    suivi = client.get("/admin/suivi").json()
    assert suivi["totaux"]["apprenants"] == 1 and suivi["apprenants"][0]["email"] == "awa@academy-demo.ci"


def test_daily_reminder_once_and_only_if_goal_not_met(app, make_user, db, clock, monkeypatch):
    from app.models import DailyActivity
    from app.rappels import send_daily_reminders

    sent = []
    monkeypatch.setattr("app.rappels.send_mail", lambda settings, to, subject, text: sent.append(to))
    user = make_user(reminder_hour=18)
    make_user(email="sans-rappel@academy-demo.ci")
    settings = app.state.settings
    assert send_daily_reminders(db, settings, clock.now) == 0  # 10 h : pas encore l'heure
    clock.advance(hours=8)  # 18 h à Abidjan
    assert send_daily_reminders(db, settings, clock.now) == 1 and sent == [user.email]
    assert send_daily_reminders(db, settings, clock.now) == 0  # une fois par jour
    clock.advance(days=1)
    db.add(DailyActivity(user_id=user.id, day=clock.now.date(), active_seconds=1800, goal_seconds=1800, goal_met=True))
    db.commit()
    assert send_daily_reminders(db, settings, clock.now) == 0  # objectif atteint


def test_progress_reset_keeps_credentials(client, make_user, db):
    from app.models import LessonProgress

    user = make_user(xp=500, grade_level=1)
    db.add(LessonProgress(user_id=user.id, lesson_id="contacts-01", odoo_version="19", best_score=100))
    db.commit()
    csrf = login(client)
    wrong = client.post("/me/reinitialiser-progression", json={"password": "faux"}, headers=_h(csrf))
    assert wrong.status_code == 400
    ok = client.post("/me/reinitialiser-progression", json={"password": PASSWORD}, headers=_h(csrf))
    assert ok.status_code == 200
    db.refresh(user)
    assert user.xp == 0 and user.grade_level == 1  # le grade obtenu reste acquis
    assert db.query(LessonProgress).count() == 0


def test_weekly_league_restarts_on_monday(client, make_user, db, clock):
    user = make_user(pseudo="awa", leaderboard_opt_in=True)
    db.add(
        LabSession(
            user_id=user.id,
            lab_id="contacts-deb-1",
            odoo_version="19",
            status="stopped",
            claimed=True,
            name="lab_0000000002",
            created_at=clock.now,
            expires_at=clock.now + timedelta(hours=3),
            last_activity_at=clock.now,
            completed_at=clock.now + timedelta(minutes=20),
        )
    )
    db.commit()
    login(client)
    assert client.get("/classement").json()["lignes"][0]["points"] == 200
    clock.advance(days=7)
    client.cookies.clear()
    login(client)
    assert client.get("/classement").json()["lignes"][0]["points"] == 0
    assert client.get("/classement?periode=total").json()["lignes"][0]["points"] == 200
