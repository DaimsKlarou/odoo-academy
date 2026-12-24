"""Académie : leçons corrigées côté serveur et test de niveau (15 questions, 12 bonnes, 20 min, 30 min)."""

import uuid

import pytest

from app.academie import load_courses
from app.domain.grades import grade_for_level
from app.entretiens import load_interviews
from app.labs.catalog import load_catalog
from app.models import PlacementAttempt, Role
from tests.conftest import login
from tests.test_labs import REPO_CONTENT

COURSES = load_courses(REPO_CONTENT)


def _csrf_headers(csrf):
    return {"X-CSRF-Token": csrf}


def _read(client, csrf, clock, lesson_id):
    """Ouvre le cours, laisse passer le temps de lecture minimal puis marque le cours comme lu."""
    client.get(f"/academie/lecons/{lesson_id}")
    clock.advance(seconds=120)
    assert client.post(f"/academie/lecons/{lesson_id}/lue", headers=_csrf_headers(csrf)).status_code == 200


def test_overview_and_lesson_hide_answers(client, make_user):
    make_user()
    login(client)
    overview = client.get("/academie").json()
    contacts = next(m for m in overview["modules"] if m["module"] == "contacts")
    assert [les["id"] for les in contacts["lessons"]][:2] == ["contacts-01", "contacts-02"]
    assert contacts["test"]["available"] is True
    lesson = client.get("/academie/lecons/contacts-01").json()
    assert lesson["lab"] is None  # le lab n'est annoncé qu'une fois le cours terminé
    assert contacts["lab_locked"] is True and all(les["lab"] is None for les in contacts["lessons"])
    assert lesson["lu"] is False and lesson["suivante"] == "contacts-02"
    assert "questions" not in lesson  # les exercices sont sur une autre page, ouverte après la lecture


def test_exercises_unlock_only_after_reading(client, make_user, clock):
    make_user()
    csrf = login(client)
    right = {q.id: q.reponse for q in COURSES.lessons["contacts-01"].questions}
    assert client.get("/academie/lecons/contacts-01/exercices").status_code == 403
    blocked = client.post("/academie/lecons/contacts-01/reponses", json={"answers": right}, headers=_csrf_headers(csrf))
    assert blocked.status_code == 403  # impossible de sauter le cours en appelant l'API
    client.get("/academie/lecons/contacts-01")
    too_fast = client.post("/academie/lecons/contacts-01/lue", headers=_csrf_headers(csrf))
    assert too_fast.status_code == 409  # lu en quelques secondes : refusé
    _read(client, csrf, clock, "contacts-01")
    exercises = client.get("/academie/lecons/contacts-01/exercices").json()
    assert len(exercises["questions"]) == len(right) and all("reponse" not in q for q in exercises["questions"])


def test_lesson_needs_70_percent_and_gives_xp_once(client, make_user, db, clock):
    user = make_user()
    csrf = login(client)
    _read(client, csrf, clock, "contacts-01")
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
    bank = {q.id: q for q in COURSES.test_banks[attempt.module]}
    answers = {}
    for index, item in enumerate(attempt.questions):
        right = item["ordre"].index(bank[item["id"]].reponse)
        answers[item["id"]] = right if index < correct_count else (right + 1) % len(item["ordre"])
    return answers


def test_placement_test_pass_validates_the_module(client, make_user, db):
    make_user()
    csrf = login(client)
    # Avant : ni liste, ni fiche, ni lien dans le cours.
    assert client.get("/labs").json() == []
    assert client.get("/labs/contacts-deb-1").status_code == 403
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
    # Après : le test de niveau a validé le cours, donc le lab de ce module est débloqué.
    assert contacts["lab_locked"] is False and contacts["lessons"][0]["lab"] == "contacts-deb-1"
    assert "contacts-deb-1" in [lab["id"] for lab in client.get("/labs").json()]
    assert client.get("/labs/contacts-deb-1").status_code == 200
    assert client.get("/academie/lecons/contacts-01").json()["lab"] == "contacts-deb-1"
    assert "ventes-deb-1" not in [lab["id"] for lab in client.get("/labs").json()]  # les autres modules restent fermés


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


def test_radar_counts_validated_lessons_per_domain(client, make_user, db, clock):
    from app.models import LessonProgress

    user = make_user()
    for lesson in COURSES.module_lessons("contacts"):
        db.add(
            LessonProgress(
                user_id=user.id, lesson_id=lesson.id, odoo_version="19", best_score=100, validated_at=clock.now
            )
        )
    db.commit()
    login(client)
    radar = client.get("/academie/radar").json()
    axes = {a["code"]: a for a in radar["axes"]}
    assert len(axes) == 7 and axes["commerce"]["validees"] == len(COURSES.module_lessons("contacts"))
    assert 0 < axes["commerce"]["pourcentage"] < 100 and axes["technique"]["pourcentage"] == 0
    assert radar["lecons_total"] == len(COURSES.lessons)


DOC_BASE = "https://www.odoo.com/documentation/19.0/fr/applications/"


def _module(client, code):
    return next(m for m in client.get("/academie").json()["modules"] if m["module"] == code)


def test_every_content_file_declares_its_cible(tmp_path):
    lesson = (REPO_CONTENT / "cours" / "contacts" / "01-fiches-contact.yaml").read_text(encoding="utf-8")
    folder = tmp_path / "cours" / "contacts"
    folder.mkdir(parents=True)
    for bad in (lesson.replace("cible: Stg\n", ""), lesson.replace("cible: Stg\n", "cible: Junior\n")):
        (folder / "01.yaml").write_text(bad, encoding="utf-8")
        with pytest.raises(ValueError, match="cible"):
            load_courses(tmp_path)


def test_a_trainee_never_sees_the_chapters_of_higher_grades(client, make_user, db):
    user = make_user()
    csrf = login(client)
    ventes = _module(client, "ventes")
    assert {les["cible"] for les in ventes["lessons"]} == {1}
    assert ventes["a_venir"][0]["grade"] == "Stagiaire Odoo" and ventes["a_venir"][0]["lecons"] > 0
    # Droits d'accès : cible Confirmé. Ni la lecture, ni les exercices, ni les réponses ne passent par l'API.
    refused = client.get("/academie/lecons/ventes-08")
    assert refused.status_code == 403 and "Développeur" in refused.json()["detail"]
    assert client.get("/academie/lecons/ventes-08/exercices").status_code == 403
    assert client.post("/academie/lecons/ventes-08/lue", headers=_csrf_headers(csrf)).status_code == 403
    answers = client.post("/academie/lecons/ventes-08/reponses", json={"answers": {}}, headers=_csrf_headers(csrf))
    assert answers.status_code == 403
    user.grade_level = 1
    db.commit()
    assert {les["cible"] for les in _module(client, "ventes")["lessons"]} == {1, 2}


def test_the_next_lesson_never_leads_above_the_grade(client, make_user):
    make_user()
    login(client)
    last = _module(client, "ventes")["lessons"][-1]["id"]
    assert client.get(f"/academie/lecons/{last}").json()["suivante"] is None


def test_the_teaching_team_sees_every_chapter(client, make_user):
    make_user(role=Role.FORMATEUR)
    login(client)
    assert _module(client, "ventes")["a_venir"] == []
    assert client.get("/academie/lecons/ventes-08").status_code == 200


def test_placement_test_stays_within_the_grade(client, make_user, db):
    user = make_user()
    csrf = login(client)
    assert client.post("/academie/modules/ventes/test", headers=_csrf_headers(csrf)).status_code == 404
    user.grade_level = 1
    db.commit()
    started = client.post("/academie/modules/ventes/test", headers=_csrf_headers(csrf)).json()
    cibles = {q.id: q.cible for q in COURSES.test_banks["ventes"]}
    assert all(cibles[q["id"]] <= 2 for q in started["questions"])
    right = _answers_for(db, started["attempt_id"], 15)
    done = client.post(
        f"/academie/tests/{started['attempt_id']}/reponses",
        json={"answers": right},
        headers=_csrf_headers(csrf),
    )
    assert done.json()["passed"] is True
    ventes = _module(client, "ventes")
    assert ventes["module_validated"] is True and any(lab["id"] == "ventes-deb-1" for lab in ventes["labs"])
    # Grade suivant : les chapitres validés le restent, les nouveaux s'ajoutent, le lab gagné ne se referme pas.
    user.grade_level = 3
    db.commit()
    ventes = _module(client, "ventes")
    assert ventes["module_validated"] is False and ventes["test"]["passed"] is False
    assert any(lab["id"] == "ventes-deb-1" for lab in ventes["labs"])


def test_training_questions_stay_within_the_grade(client, make_user):
    make_user()
    login(client)
    for _ in range(5):
        for question in client.get("/entrainement?module=securite").json().get("questions", []):
            raise AssertionError(question)


def test_modules_stay_digestible_and_every_grade_is_reachable():
    """Jamais plus de 8 chapitres d'une même cible par module, et assez d'XP à sa portée pour changer de grade."""
    labs = [lab for lab in load_catalog(REPO_CONTENT).values() if lab.kind == "lab"]
    for module in {les.module for les in COURSES.lessons.values()}:
        for cible in range(1, 8):
            count = sum(les.module == module and les.cible == cible for les in COURSES.lessons.values())
            assert count <= 8, f"{module} : {count} chapitres pour la cible {cible}, prévoir une partie 2"
    for level in range(1, 7):  # le grade RSI se gagne aussi par l'aventure et les études de cas
        xp = sum(les.xp for les in COURSES.lessons.values() if les.cible <= level)
        xp += sum(lab.xp for lab in labs if lab.cible <= level)
        assert xp >= grade_for_level(level).xp_required, f"grade {level} : {xp} XP accessibles"


def test_an_interview_never_requires_content_above_its_grade():
    labs = load_catalog(REPO_CONTENT)
    for interview in load_interviews(REPO_CONTENT).values():
        assert labs[interview.pratique_lab].cible <= interview.grade, interview.grade
        for module in interview.modules_requis:
            assert COURSES.module_lessons(module, interview.grade), f"grade {interview.grade} : {module} vide"


def _apercu_apps(data):
    return [app for famille in data["familles"] for app in famille["applications"]]


def test_apercu_needs_a_login(client):
    assert client.get("/academie/apercu").status_code == 401


def test_apercu_missing_content_does_not_block_startup(tmp_path):
    from app.routers.academie import load_apercu

    assert load_apercu(tmp_path) is None  # l'API démarre ; la route répond 404
    assert load_apercu(REPO_CONTENT)["familles"]  # le vrai contenu du dépôt, lui, se charge


def test_apercu_is_readable_by_a_plain_learner_and_stays_consistent(client, make_user):
    make_user()  # apprenant sans aucun droit particulier
    login(client)
    response = client.get("/academie/apercu")
    assert response.status_code == 200
    data = response.json()
    apps = _apercu_apps(data)
    names = [app["nom"] for app in apps]
    assert len(names) == len(set(names)), "une application est listée deux fois"
    assert not set(names) & set(data["couvertes"]), "une application couverte est listée comme hors programme"
    assert all(famille["applications"] for famille in data["familles"])
    # Les chiffres annoncés dans l'introduction suivent le contenu réel.
    assert f"approfondit {len(data['couvertes'])} applications" in data["introduction"]
    assert f"les {len(apps)} autres" in data["introduction"]
    assert {app["edition"] for app in apps} <= {"Community", "Enterprise"}
    assert all(app["resume"] and app["technique"] for app in apps)


def test_apercu_links_only_point_to_the_official_odoo_sites(client, make_user):
    make_user()
    login(client)
    data = client.get("/academie/apercu").json()
    assert data["runbot"]["url"] == "https://runbot.odoo.com"
    assert data["documentation"]["url"] == "https://www.odoo.com/documentation/19.0/fr/applications.html"
    links = [app["doc_url"] for app in _apercu_apps(data) if app["doc_url"]]
    assert links, "aucun lien de documentation"
    assert all(url.startswith(DOC_BASE) and url.endswith(".html") for url in links)
    assert len(links) == len(set(links)), "deux applications pointent vers la même page de documentation"
