"""Instance libre (bac à sable) : ouverte sans prérequis, jamais notée, arrêtée 40 minutes après être prête.

Moteur de labs simulé (celui de test_labs.py) : aucun Docker n'est nécessaire.
"""

from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.academie import load_courses
from app.labs import service
from app.main import create_app
from app.models import LabSession, LabStatus
from tests.conftest import login
from tests.test_labs import FAKE_CHECK, FAKE_LAB, FAKE_LESSON, FakeBackend, unlock_course

INSTANCE = """
titre: Instance Odoo libre
version: 19
donnees_demo: true
odoo_modules: [crm, sale_management]
applications: [CRM, Ventes]
description: Un Odoo de démonstration pour s'entraîner.
"""


@pytest.fixture
def content_dir(tmp_path) -> Path:
    lab = tmp_path / "labs" / "contacts-deb-9"
    lab.mkdir(parents=True)
    (lab / "lab.yaml").write_text(FAKE_LAB, encoding="utf-8")
    (lab / "seed.py").write_text("pass\n", encoding="utf-8")
    (lab / "check.py").write_text(FAKE_CHECK, encoding="utf-8")
    course = tmp_path / "cours" / "contacts"
    course.mkdir(parents=True)
    for n in (1, 2):
        (course / f"0{n}-test.yaml").write_text(FAKE_LESSON.format(n=n), encoding="utf-8")
    sandbox = tmp_path / "bac-a-sable"
    sandbox.mkdir()
    (sandbox / "instance.yaml").write_text(INSTANCE, encoding="utf-8")
    return tmp_path


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


@pytest.fixture
def client(app, settings, content_dir, backend, clock, monkeypatch) -> TestClient:
    monkeypatch.setattr(service, "utcnow", clock)  # l'heure « prête » suit l'horloge des tests
    monkeypatch.setattr(service, "_spawn", lambda fn, *args: fn(*args))  # file d'attente : démarrage immédiat
    sandbox_settings = settings.model_copy(update={"content_dir": content_dir, "labs_max_active": 2})
    application = create_app(sandbox_settings, engine=app.state.engine, lab_backend=backend)
    application.dependency_overrides = app.dependency_overrides
    return TestClient(application, base_url="https://testserver")


def _launch(client, csrf):
    return client.post("/bac-a-sable/sessions", headers={"X-CSRF-Token": csrf})


def _sandbox_session(db) -> LabSession:
    db.expire_all()
    return db.scalar(select(LabSession).where(LabSession.lab_id == "bac-a-sable"))


def test_any_learner_can_launch_it_without_a_course(client, make_user, backend):
    make_user()  # aucun cours terminé, aucun test de niveau
    csrf = login(client)
    info = client.get("/bac-a-sable").json()
    assert info["minutes"] == 40 and info["applications"] == ["CRM", "Ventes"]
    assert info["session"] is None and info["autre_lab"] is None

    response = _launch(client, csrf)
    assert response.status_code == 202
    current = client.get("/labs/sessions/current").json()
    assert current["lab_id"] == "bac-a-sable" and current["status"] == "running"
    assert current["odoo_version"] == "19"
    assert current["consultant"]["login"] == "consultant"
    assert client.get("/bac-a-sable").json()["session"]["id"] == current["id"]
    assert len(backend.started) == 1
    assert _launch(client, csrf).json()["id"] == current["id"]  # relancer ne recrée pas l'instance
    assert len(backend.started) == 1


def test_it_stops_40_minutes_after_being_ready_without_extension(client, make_user, backend, clock, db):
    make_user()
    csrf = login(client)
    _launch(client, csrf)
    ready = clock.now
    assert _sandbox_session(db).expires_at == ready + timedelta(minutes=40)

    clock.advance(minutes=25)
    session = _sandbox_session(db)
    session.last_activity_at = clock.now  # l'apprenant travaille dans Odoo : pas d'arrêt pour inactivité
    db.commit()
    clock.advance(minutes=14)
    client.post("/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert client.get("/labs/sessions/current").json()["status"] == "running"  # 39 minutes

    clock.advance(minutes=2)
    assert client.get("/labs/sessions/current").status_code == 404
    assert backend.stopped == backend.started
    assert _sandbox_session(db).status == LabStatus.STOPPED


def test_it_is_never_graded(client, make_user):
    make_user()
    csrf = login(client)
    session_id = _launch(client, csrf).json()["id"]
    response = client.post(f"/labs/sessions/{session_id}/check", headers={"X-CSRF-Token": csrf})
    assert response.status_code == 409
    assert "pas notée" in response.json()["detail"]


def test_it_is_not_listed_or_started_as_a_lab(client, make_user, db, content_dir):
    user = make_user()
    unlock_course(db, user, load_courses(content_dir))
    csrf = login(client)
    assert "bac-a-sable" not in [lab["id"] for lab in client.get("/labs").json()]
    assert client.get("/labs/bac-a-sable").status_code == 404
    assert client.post("/labs/bac-a-sable/sessions", headers={"X-CSRF-Token": csrf}).status_code == 404
    assert client.post("/labs/bac-a-sable/prepare", headers={"X-CSRF-Token": csrf}).status_code == 404


def test_it_counts_as_the_learner_active_lab(client, make_user, db, content_dir):
    user = make_user()
    unlock_course(db, user, load_courses(content_dir))
    csrf = login(client)
    client.post("/labs/contacts-deb-9/sessions", headers={"X-CSRF-Token": csrf})
    assert client.get("/bac-a-sable").json()["autre_lab"] == "contacts-deb-9"
    assert _launch(client, csrf).status_code == 409


def test_waking_up_or_waiting_in_the_queue_never_extends_it(client, make_user, backend, clock, db, content_dir):
    courses = load_courses(content_dir)
    make_user()
    csrf = login(client)
    _launch(client, csrf)
    deadline = _sandbox_session(db).expires_at

    clock.advance(minutes=11)  # sans trafic : mise en veille, base conservée
    assert service.hibernate_idle(db, backend, client.app.state.settings, clock.now) == 1
    client.cookies.clear()
    for email in ("b@academy-demo.ci", "c@academy-demo.ci"):  # les deux places sont prises pendant la veille
        unlock_course(db, make_user(email=email), courses)
        client.post("/labs/contacts-deb-9/sessions", headers={"X-CSRF-Token": login(client, email)})
        client.cookies.clear()
    csrf = login(client)
    assert _launch(client, csrf).json()["status"] == "queued"  # reprise demandée : file d'attente
    assert _sandbox_session(db).expires_at == deadline
    client.cookies.clear()

    other = login(client, "c@academy-demo.ci")
    other_id = client.get("/labs/sessions/current").json()["id"]
    stopped = client.delete(f"/labs/sessions/{other_id}", headers={"X-CSRF-Token": other})  # une place se libère
    assert stopped.status_code == 204
    session = _sandbox_session(db)
    assert session.status == LabStatus.RUNNING
    assert session.expires_at == deadline
