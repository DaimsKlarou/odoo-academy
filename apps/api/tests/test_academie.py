"""Académie : leçons corrigées côté serveur et test de niveau (15 questions, 12 bonnes, 20 min, 30 min)."""

import uuid

from app.academie import load_courses
from app.models import PlacementAttempt
from tests.conftest import login
from tests.test_labs import REPO_CONTENT

COURSES = load_courses(REPO_CONTENT)


def _csrf_headers(csrf):
    return {"X-CSRF-Token": csrf}


def test_overview_and_lesson_hide_answers(client, make_user):
    make_user()
    login(client)
    overview = client.get("/academie").json()
    contacts = next(m for m in overview["modules"] if m["module"] == "contacts")
    assert [les["id"] for les in contacts["lessons"]] == ["contacts-01", "contacts-02"]
    assert contacts["test"]["available"] is True
    lesson = client.get("/academie/lecons/contacts-01").json()
    assert lesson["lab"] == "contacts-deb-1"
    assert all("reponse" not in q for q in lesson["questions"])  # les bonnes réponses restent sur le serveur


def test_lesson_needs_70_percent_and_gives_xp_once(client, make_user, db):
    user = make_user()
    csrf = login(client)
    lesson = COURSES.lessons["contacts-01"]
    wrong = {q.id: (q.reponse + 1) % len(q.choix) for q in lesson.questions}
    failed = client.post("/academie/lecons/contacts-01/reponses", json={"answers": wrong}, headers=_csrf_headers(csrf))
    assert failed.json()["passed"] is False and failed.json()["xp_awarded"] == 0

    right = {q.id: q.reponse for q in lesson.questions}
    passed = client.post("/academie/lecons/contacts-01/reponses", json={"answers": right}, headers=_csrf_headers(csrf))
    assert passed.json()["passed"] is True and passed.json()["xp_awarded"] == 30
    again = client.post("/academie/lecons/contacts-01/reponses", json={"answers": right}, headers=_csrf_headers(csrf))
    assert again.json()["xp_awarded"] == 0
    db.refresh(user)
    assert user.xp == 30


def _answers_for(db, attempt_id, correct_count):
    """Réponses dans l'ordre présenté : les `correct_count` premières justes, les autres fausses."""
    attempt = db.get(PlacementAttempt, uuid.UUID(attempt_id))
    bank = {q.id: q for q in COURSES.test_banks["contacts"]}
    answers = {}
    for index, item in enumerate(attempt.questions):
        right = item["ordre"].index(bank[item["id"]].reponse)
        answers[item["id"]] = right if index < correct_count else (right + 1) % len(item["ordre"])
    return answers


def test_placement_test_pass_validates_the_module(client, make_user, db):
    make_user()
    csrf = login(client)
    test = client.post("/academie/modules/contacts/test", headers=_csrf_headers(csrf)).json()
    assert len(test["questions"]) == 15 and test["pass_mark"] == 12
    result = client.post(
        f"/academie/tests/{test['attempt_id']}/reponses",
        json={"answers": _answers_for(db, test["attempt_id"], 12)},
        headers=_csrf_headers(csrf),
    ).json()
    assert result["passed"] is True and result["score"] == 12
    contacts = next(m for m in client.get("/academie").json()["modules"] if m["module"] == "contacts")
    assert contacts["module_validated"] is True and contacts["test"]["passed"] is True


def test_failed_test_imposes_30_minutes(client, make_user, db, clock):
    make_user()
    csrf = login(client)
    test = client.post("/academie/modules/contacts/test", headers=_csrf_headers(csrf)).json()
    result = client.post(
        f"/academie/tests/{test['attempt_id']}/reponses",
        json={"answers": _answers_for(db, test["attempt_id"], 11)},
        headers=_csrf_headers(csrf),
    ).json()
    assert result["passed"] is False and result["retry_after_minutes"] == 30
    assert client.post("/academie/modules/contacts/test", headers=_csrf_headers(csrf)).status_code == 429
    clock.advance(minutes=31)
    csrf = client.post("/auth/refresh", headers=_csrf_headers(csrf)).json()["csrf_token"]
    assert client.post("/academie/modules/contacts/test", headers=_csrf_headers(csrf)).status_code == 200


def test_late_answers_are_refused(client, make_user, db, clock):
    make_user()
    csrf = login(client)
    test = client.post("/academie/modules/contacts/test", headers=_csrf_headers(csrf)).json()
    clock.advance(minutes=14)
    csrf = client.post("/auth/refresh", headers=_csrf_headers(csrf)).json()["csrf_token"]
    clock.advance(minutes=7)  # 21 min : délai de 20 min dépassé
    csrf = client.post("/auth/refresh", headers=_csrf_headers(csrf)).json()["csrf_token"]
    result = client.post(
        f"/academie/tests/{test['attempt_id']}/reponses",
        json={"answers": _answers_for(db, test["attempt_id"], 15)},
        headers=_csrf_headers(csrf),
    ).json()
    assert result["expired"] is True and result["passed"] is False


def test_cannot_answer_someone_elses_test(client, make_user):
    make_user()
    test = client.post("/academie/modules/contacts/test", headers=_csrf_headers(login(client))).json()
    client.cookies.clear()
    make_user(email="autre@academy-demo.ci")
    csrf = login(client, "autre@academy-demo.ci")
    response = client.post(
        f"/academie/tests/{test['attempt_id']}/reponses", json={"answers": {}}, headers=_csrf_headers(csrf)
    )
    assert response.status_code == 404
