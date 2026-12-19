"""Cloche de notifications : liste, non lues, isolation entre comptes, historique de 30 jours, producteurs."""

from datetime import timedelta

from sqlalchemy import select

from app.models import Conversation, Notification, Role
from app.notifications import notify
from tests.conftest import login
from tests.test_entretiens import GOOD_ORAL, _h, _pass_all_but_oral, _start, _validate_contacts


def _notifications(client) -> dict:
    return client.get("/me/notifications").json()


def grade_room(client, level: int) -> int:
    """Identifiant du groupe officiel d'un grade (créés à la première ouverture de la messagerie)."""
    client.get("/messagerie/conversations")
    with client.app.state.sessionmaker() as session:
        return session.scalar(select(Conversation.id).where(Conversation.grade_level == level))


def _post(client, csrf, room: int, body: str):
    conv = grade_room(client, room)
    return client.post(f"/messagerie/conversations/{conv}/messages", json={"body": body}, headers=_h(csrf))


def test_a_new_account_has_no_notification(client, make_user):
    make_user()
    login(client)
    assert _notifications(client) == {"unread": 0, "items": []}


def test_unread_count_list_and_mark_all_read(client, make_user, db, clock):
    user = make_user()  # apprenant
    csrf = login(client)
    notify(db, user.id, "grade", {"grade": 1, "titre": "Stagiaire Odoo"}, clock.now)
    clock.advance(minutes=1)
    notify(db, user.id, "mention", {"room": 0, "auteur": "Koffi", "extrait": "salut"}, clock.now)
    db.commit()

    data = _notifications(client)
    assert data["unread"] == 2
    assert [n["kind"] for n in data["items"]] == ["mention", "grade"]  # la plus récente d'abord
    assert not any(n["read"] for n in data["items"])
    assert data["items"][0]["payload"]["auteur"] == "Koffi"

    done = client.post("/me/notifications/lues", headers=_h(csrf)).json()
    assert done["unread"] == 0 and all(n["read"] for n in done["items"])
    # Idempotent, et ce qui arrive ensuite est de nouveau non lu.
    assert client.post("/me/notifications/lues", headers=_h(csrf)).json()["unread"] == 0
    notify(db, user.id, "mention", {"room": 0, "auteur": "Koffi", "extrait": "re"}, clock.now)
    db.commit()
    assert _notifications(client)["unread"] == 1


def test_limit_is_bounded_but_unread_counts_everything(client, make_user, db, clock):
    user = make_user()
    login(client)
    for i in range(5):
        notify(db, user.id, "mention", {"room": 0, "auteur": "Koffi", "extrait": str(i)}, clock.now)
    db.commit()
    data = client.get("/me/notifications?limit=2").json()
    assert data["unread"] == 5 and [n["payload"]["extrait"] for n in data["items"]] == ["4", "3"]
    assert client.get("/me/notifications?limit=0").status_code == 422
    assert client.get("/me/notifications?limit=51").status_code == 422


def test_login_and_csrf_are_required(client, make_user):
    make_user()
    assert client.get("/me/notifications").status_code == 401
    assert client.post("/me/notifications/lues").status_code in (401, 403)
    login(client)
    assert client.post("/me/notifications/lues").status_code == 403  # sans jeton CSRF


def test_notifications_stay_private_to_their_owner(client, make_user, db, clock):
    awa = make_user()
    koffi = make_user(email="koffi@academy-demo.ci")
    notify(db, awa.id, "grade", {"grade": 1, "titre": "Stagiaire Odoo"}, clock.now)
    db.commit()

    login(client, "koffi@academy-demo.ci")
    assert _notifications(client) == {"unread": 0, "items": []}
    csrf = login(client, "koffi@academy-demo.ci")
    client.post("/me/notifications/lues", headers=_h(csrf))  # ne doit toucher que les siennes
    db.expire_all()
    assert db.query(Notification).filter_by(user_id=awa.id, read_at=None).count() == 1
    assert db.query(Notification).filter_by(user_id=koffi.id).count() == 0


def test_history_is_limited_to_30_days_and_purged_per_person(client, make_user, db, clock):
    awa = make_user()
    koffi = make_user(email="koffi@academy-demo.ci")
    old = clock.now - timedelta(days=31)
    for user in (awa, koffi):
        db.add(Notification(user_id=user.id, kind="grade", payload={"grade": 1}, created_at=old))
    db.commit()

    login(client)
    assert _notifications(client) == {"unread": 0, "items": []}  # plus de 30 jours : n'apparaît plus
    notify(db, awa.id, "mention", {"room": 0, "auteur": "Koffi", "extrait": "x"}, clock.now)
    db.commit()
    assert [n.kind for n in db.query(Notification).filter_by(user_id=awa.id)] == ["mention"]  # l'ancienne est purgée
    assert db.query(Notification).filter_by(user_id=koffi.id).count() == 1  # celle d'une autre personne : intacte


def test_mentions_only_reach_active_people_who_can_read_the_room(client, make_user, db):
    make_user(pseudo="awa_x", grade_level=1)
    make_user(email="bob@academy-demo.ci", pseudo="Bob.K", grade_level=1)
    make_user(email="carl@academy-demo.ci", pseudo="carl", grade_level=0)  # grade 1 pas encore obtenu
    make_user(email="mentor@academy-demo.ci", role=Role.MENTOR, pseudo="mentor1")
    make_user(email="dave@academy-demo.ci", pseudo="dave", grade_level=1, is_active=False)
    csrf = login(client)

    text = "Salut @bob.k, @CARL et @mentor1 ! @dave @awa_x @inconnu (écrire à awa@bob.k.com)"
    assert _post(client, csrf, 1, text).status_code == 201

    client.cookies.clear()
    login(client, "bob@academy-demo.ci")
    bob = _notifications(client)
    assert bob["unread"] == 1
    assert bob["items"][0]["kind"] == "mention"
    payload = bob["items"][0]["payload"]
    assert payload["auteur"] == "awa_x" and payload["extrait"] == text[:80]
    assert payload["groupe"] == "Espace Stagiaire Odoo" and payload["conversation_id"] == grade_room(client, 1)
    client.cookies.clear()
    login(client, "mentor@academy-demo.ci")
    assert _notifications(client)["unread"] == 1  # l'équipe pédagogique lit tous les espaces
    client.cookies.clear()
    login(client, "carl@academy-demo.ci")
    assert _notifications(client)["unread"] == 0  # un espace fermé n'est pas révélé par une mention
    # Ni l'auteur (lui-même), ni le compte désactivé, ni l'adresse e-mail prise pour une mention.
    db.expire_all()
    assert db.query(Notification).count() == 2


def test_a_mention_counts_once_whatever_the_case_and_punctuation(client, make_user, db):
    make_user(pseudo="awa_x")
    make_user(email="bob@academy-demo.ci", pseudo="Bob.K")
    csrf = login(client)
    assert _post(client, csrf, 0, "@bob.k @BOB.K @Bob.K merci @bob.k.").status_code == 201
    db.expire_all()
    assert db.query(Notification).count() == 1


def test_one_message_cannot_flood_more_than_five_people(client, make_user, db):
    make_user(pseudo="awa_x")
    for i in range(7):
        make_user(email=f"u{i}@academy-demo.ci", pseudo=f"membre_{i}")
    csrf = login(client)
    assert _post(client, csrf, 0, " ".join(f"@membre_{i}" for i in range(7))).status_code == 201
    db.expire_all()
    assert db.query(Notification).count() == 5


def test_a_refused_message_notifies_nobody(client, make_user, db):
    make_user(pseudo="awa_x")  # grade 0 : l'espace du grade 1 lui est fermé
    make_user(email="bob@academy-demo.ci", pseudo="bob", grade_level=1)
    csrf = login(client)
    assert _post(client, csrf, 1, "@bob regarde").status_code == 403
    db.expire_all()
    assert db.query(Notification).count() == 0


def test_passing_an_interview_notifies_the_new_grade_and_the_certificate(client, make_user, db, clock):
    user = make_user()  # apprenant
    csrf = login(client)
    _validate_contacts(db, user, clock)
    attempt_id = _start(client, csrf).json()["id"]
    _pass_all_but_oral(client, csrf, db, user, clock, attempt_id)
    assert _notifications(client)["items"] == []  # rien tant que l'entretien n'est pas réussi

    client.post(f"/entretiens/{attempt_id}/oral", json={"reponses": GOOD_ORAL}, headers=_h(csrf))
    by_kind = {n["kind"]: n["payload"] for n in _notifications(client)["items"]}
    assert set(by_kind) == {"grade", "certificat"}
    assert by_kind["grade"] == {"grade": 1, "titre": "Stagiaire Odoo"}
    assert by_kind["certificat"]["numero"] == "OA-19-2026-STG-00001"


def test_a_failed_interview_notifies_nothing(client, make_user, db, clock):
    user = make_user()
    csrf = login(client)
    _validate_contacts(db, user, clock)
    attempt_id = _start(client, csrf).json()["id"]
    _pass_all_but_oral(client, csrf, db, user, clock, attempt_id)
    vague = {"o1": "Je ne sais pas.", "o2": "", "o3": ""}
    client.post(f"/entretiens/{attempt_id}/oral", json={"reponses": vague}, headers=_h(csrf))
    assert _notifications(client) == {"unread": 0, "items": []}
