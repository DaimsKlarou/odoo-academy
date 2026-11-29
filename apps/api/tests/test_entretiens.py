"""Entretien d'embauche (4 épreuves, 70 % et 50 % par épreuve, 48 h après un échec) et certificats."""

import uuid
from datetime import timedelta

from app.academie import load_courses
from app.entretiens import load_interviews, normalize, outcome, score_oral
from app.models import InterviewAttempt, LabAttempt, LabSession, LessonProgress
from tests.conftest import login
from tests.test_labs import REPO_CONTENT

INTERVIEW = load_interviews(REPO_CONTENT)[1]
COURSES = load_courses(REPO_CONTENT)
GOOD_ORAL = {
    "o1": "Je conseille d'archiver la fiche : supprimer ferait perdre l'historique des factures.",
    "o2": "Une société regroupe des personnes rattachées et des adresses de livraison ou de facturation.",
    "o3": "J'utilise la colonne id (identifiant externe), puis je vérifie les doublons et je les fusionne.",
}


def _h(csrf):
    return {"X-CSRF-Token": csrf}


def _validate_contacts(db, user, clock):
    for lesson in COURSES.module_lessons("contacts"):
        db.add(
            LessonProgress(
                user_id=user.id, lesson_id=lesson.id, odoo_version="19", best_score=100, validated_at=clock.now
            )
        )
    db.commit()


def _right_answers(db, attempt_id, epreuve, bank, wrong=0):
    """Réponses dans l'ordre présenté ; les `wrong` premières sont fausses."""
    db.expire_all()
    attempt = db.get(InterviewAttempt, uuid.UUID(attempt_id))
    by_id = {q.id: q for q in bank}
    answers = {}
    for index, item in enumerate(attempt.questions[epreuve]):
        right = item["ordre"].index(by_id[item["id"]].reponse)
        answers[item["id"]] = (right + 1) % len(item["ordre"]) if index < wrong else right
    return answers


def _lab_session(db, user, clock, *, completed=True, created_delta=timedelta(minutes=1)):
    session = LabSession(
        user_id=user.id,
        lab_id=INTERVIEW.pratique_lab,
        odoo_version="19",
        status="ready",
        claimed=True,
        name=f"lab_{uuid.uuid4().hex[:10]}",
        created_at=clock.now + created_delta,
        expires_at=clock.now + timedelta(hours=2),
        last_activity_at=clock.now,
        completed_at=clock.now + timedelta(minutes=10) if completed else None,
    )
    db.add(session)
    db.commit()
    return session


def _start(client, csrf):
    return client.post("/entretiens/1", headers=_h(csrf))


def _pass_all_but_oral(client, csrf, db, user, clock, attempt_id):
    for epreuve, bank in (("technique", INTERVIEW.technique), ("situation", INTERVIEW.situation)):
        response = client.post(
            f"/entretiens/{attempt_id}/epreuves/{epreuve}",
            json={"answers": _right_answers(db, attempt_id, epreuve, bank)},
            headers=_h(csrf),
        )
        assert response.status_code == 200, response.text
    assert client.post(f"/entretiens/{attempt_id}/pratique/demarrer", headers=_h(csrf)).status_code == 200
    _lab_session(db, user, clock)
    assert client.post(f"/entretiens/{attempt_id}/pratique", headers=_h(csrf)).json()["terminees"] == [
        "technique",
        "pratique",
        "situation",
    ]


def test_grading_rules():
    assert outcome({"technique": 70, "pratique": 70, "situation": 70, "oral": 70}) == (70, True)
    assert outcome({"technique": 100, "pratique": 100, "situation": 100, "oral": 40}) == (85, False)
    assert outcome({"technique": 100, "pratique": 100, "situation": 100}) == (75, False)  # épreuve manquante = 0
    assert normalize("Sociétés ÉLÉMENTS") == "societes elements"
    assert score_oral(INTERVIEW.oral[0], GOOD_ORAL["o1"])[0] == 100
    assert score_oral(INTERVIEW.oral[0], "")[0] == 0


def test_interview_needs_the_conditions(client, make_user, db, clock):
    user = make_user()
    csrf = login(client)
    cible = client.get("/entretiens").json()["cible"]
    assert cible["level"] == 1 and cible["contenu_disponible"] is True and cible["conditions_ok"] is False
    assert _start(client, csrf).status_code == 403
    assert client.post("/entretiens/2", headers=_h(csrf)).status_code == 409  # pas le prochain grade

    _validate_contacts(db, user, clock)
    assert client.get("/entretiens").json()["cible"]["conditions_ok"] is True
    state = _start(client, csrf).json()
    assert len(state["technique"]) == INTERVIEW.technique_tirage
    assert all("reponse" not in q for q in state["technique"] + state["situation"]["questions"])
    # Relancer reprend l'entretien en cours au lieu d'en créer un autre.
    assert _start(client, csrf).json()["id"] == state["id"]


def test_passed_interview_gives_grade_xp_and_a_verifiable_certificate(client, make_user, db, clock):
    user = make_user()
    csrf = login(client)
    _validate_contacts(db, user, clock)
    attempt_id = _start(client, csrf).json()["id"]
    _pass_all_but_oral(client, csrf, db, user, clock, attempt_id)
    state = client.post(f"/entretiens/{attempt_id}/oral", json={"reponses": GOOD_ORAL}, headers=_h(csrf)).json()

    result = state["resultat"]
    assert result["passed"] is True and result["total"] == 100
    assert result["certificat"] == "OA-19-2026-STG-00001"
    db.refresh(user)
    assert user.grade_level == 1 and user.xp == 500
    mine = client.get("/certificats").json()
    assert [c["numero"] for c in mine] == ["OA-19-2026-STG-00001"] and mine[0]["mention"] == "Très bien"
    # Une épreuve ne se repasse pas.
    again = client.post(f"/entretiens/{attempt_id}/oral", json={"reponses": GOOD_ORAL}, headers=_h(csrf))
    assert again.status_code == 409

    client.cookies.clear()  # page publique : sans session
    public = client.get("/verifier/OA-19-2026-STG-00001")
    assert public.status_code == 200
    assert set(public.json()) == {"numero", "nom", "grade_titre", "odoo_version", "mention", "date"}
    assert public.json()["nom"] == "Awa" and public.json()["grade_titre"] == "Stagiaire Odoo"
    assert client.get("/verifier/OA-19-2026-STG-99999").status_code == 404
    assert client.get("/verifier/n-importe-quoi").status_code == 404


def test_failed_interview_reports_and_waits_48_hours(client, make_user, db, clock):
    user = make_user()
    csrf = login(client)
    _validate_contacts(db, user, clock)
    attempt_id = _start(client, csrf).json()["id"]
    _pass_all_but_oral(client, csrf, db, user, clock, attempt_id)
    vague = {"o1": "Je ne sais pas.", "o2": "", "o3": ""}
    result = client.post(f"/entretiens/{attempt_id}/oral", json={"reponses": vague}, headers=_h(csrf)).json()[
        "resultat"
    ]
    assert result["passed"] is False and result["total"] == 75  # moyenne suffisante, mais l'oral est sous 50 %
    assert result["certificat"] is None and result["a_revoir"]
    db.refresh(user)
    assert user.grade_level == 0 and user.xp == 0

    assert _start(client, csrf).status_code == 429
    clock.advance(hours=49)
    client.cookies.clear()
    csrf = login(client)
    assert _start(client, csrf).status_code == 200


def test_practical_only_counts_a_lab_started_during_the_test(client, make_user, db, clock):
    user = make_user()
    csrf = login(client)
    _validate_contacts(db, user, clock)
    attempt_id = _start(client, csrf).json()["id"]
    assert client.post(f"/entretiens/{attempt_id}/pratique", headers=_h(csrf)).status_code == 409  # pas démarrée
    _lab_session(db, user, clock, created_delta=timedelta(minutes=-30))  # lab résolu avant l'épreuve
    clock.advance(minutes=2)
    client.post(f"/entretiens/{attempt_id}/pratique/demarrer", headers=_h(csrf))
    assert client.post(f"/entretiens/{attempt_id}/pratique", headers=_h(csrf)).status_code == 409

    session = _lab_session(db, user, clock, completed=False)
    db.add(
        LabAttempt(
            session_id=session.id,
            at=clock.now + timedelta(minutes=5),
            passed=False,
            results=[{"passed": True}, {"passed": True}, {"passed": True}, {"passed": False}],
        )
    )
    db.commit()
    clock.advance(minutes=6)
    state = client.post(f"/entretiens/{attempt_id}/pratique", headers=_h(csrf)).json()
    db.expire_all()
    assert "pratique" in state["terminees"]
    assert db.get(InterviewAttempt, uuid.UUID(attempt_id)).scores["pratique"] == 75


def test_expired_interview_is_closed_with_zeros(client, make_user, db, clock):
    user = make_user()
    csrf = login(client)
    _validate_contacts(db, user, clock)
    attempt_id = _start(client, csrf).json()["id"]
    clock.advance(minutes=121)
    client.cookies.clear()
    csrf = login(client)
    result = client.get(f"/entretiens/{attempt_id}").json()["resultat"]
    assert result["passed"] is False and result["total"] == 0


def test_interviews_and_certificates_stay_private(client, make_user, db, clock):
    user = make_user()
    csrf = login(client)
    _validate_contacts(db, user, clock)
    attempt_id = _start(client, csrf).json()["id"]
    client.cookies.clear()
    make_user(email="autre@academy-demo.ci")
    csrf = login(client, "autre@academy-demo.ci")
    assert client.get(f"/entretiens/{attempt_id}").status_code == 404
    assert client.post(f"/entretiens/{attempt_id}/terminer", headers=_h(csrf)).status_code == 404


def test_public_verification_is_rate_limited(client):
    for _ in range(30):
        assert client.get("/verifier/OA-19-2026-STG-00001").status_code == 404
    assert client.get("/verifier/OA-19-2026-STG-00001").status_code == 429
