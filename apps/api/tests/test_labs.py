"""Labs : catalogue, cycle de vie des sessions, correction, XP, sécurité.

Les tests unitaires utilisent un moteur simulé. Le test de bout en bout réel (Docker, Odoo, proxy) est lancé avec :
    ACADEMY_DOCKER_TESTS=1 uv run pytest tests/test_labs.py -k docker
"""

import os
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.labs.catalog import load_catalog
from app.labs.docker_backend import StartedLab
from app.main import create_app
from app.models import LabSession, User
from tests.conftest import PASSWORD, login

REPO_CONTENT = Path(__file__).resolve().parents[3] / "content"

FAKE_LAB = """
id: contacts-deb-9
module: contacts
niveau: debutant
titre: Lab de test
xp: 300
odoo_modules: [contacts]
ticket:
  client: Client fictif
  commune: Plateau
  interlocuteur: M. Test
  priorite: P3
  sla_minutes: 40
  message: Ticket de test
objectifs: [Résoudre le ticket]
"""

FAKE_CHECK = """
def resolu(ctx):
    return ctx.odoo.solved, "Résolu" if ctx.odoo.solved else "Pas encore résolu"

def plante(ctx):
    if ctx.odoo.crash:
        raise RuntimeError("trace interne /srv/secret")
    return True, "ok"

CHECKS = [("c1", "Ticket résolu", resolu), ("c2", "Vérification robuste", plante)]
"""


class FakeClient(SimpleNamespace):
    def close(self):
        pass


class FakeBackend:
    def __init__(self):
        self.state = SimpleNamespace(solved=False, crash=False, fail_start=False, alive=True)
        self.started: list[str] = []
        self.stopped: list[str] = []
        self.checked_alive: list[str] = []

    def ensure_running(self, name):
        self.checked_alive.append(name)
        return self.state.alive

    def start(self, lab, name):
        if self.state.fail_start:
            raise RuntimeError("Docker indisponible")
        self.started.append(name)
        return StartedLab(
            url=f"http://{name}.labs.localhost:8090",
            host=f"{name}.labs.localhost",
            secrets={"consultant": {"login": "consultant", "password": "mdp-du-lab"}, "api_keys": {"__admin__": "k"}},
        )

    def stop(self, name):
        self.stopped.append(name)

    def client(self, name, api_key):
        return FakeClient(solved=self.state.solved, crash=self.state.crash)


@pytest.fixture
def content_dir(tmp_path) -> Path:
    lab = tmp_path / "labs" / "contacts-deb-9"
    lab.mkdir(parents=True)
    (lab / "lab.yaml").write_text(FAKE_LAB, encoding="utf-8")
    (lab / "seed.py").write_text("pass\n", encoding="utf-8")
    (lab / "check.py").write_text(FAKE_CHECK, encoding="utf-8")
    return tmp_path


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


@pytest.fixture
def labs_client(app, settings, content_dir, backend, clock) -> TestClient:
    labs_settings = settings.model_copy(update={"content_dir": content_dir, "labs_max_active": 2})
    application = create_app(labs_settings, engine=app.state.engine, lab_backend=backend)
    application.dependency_overrides = app.dependency_overrides
    return TestClient(application, base_url="https://testserver")


def _start(client, csrf, lab_id="contacts-deb-9"):
    return client.post(f"/labs/{lab_id}/sessions", headers={"X-CSRF-Token": csrf})


def _check(client, csrf, session_id):
    return client.post(f"/labs/sessions/{session_id}/check", headers={"X-CSRF-Token": csrf})


# --- Catalogue ------------------------------------------------------------------------------------------------


def test_repository_catalog_is_valid():
    catalog = load_catalog(REPO_CONTENT)
    assert "contacts-deb-1" in catalog
    lab = catalog["contacts-deb-1"]
    assert lab.module == "contacts" and lab.niveau == "debutant"
    assert lab.template_name.startswith("tpl_contacts_deb_1_")


def test_catalog_rejects_a_lab_outside_its_module(content_dir):
    path = content_dir / "labs" / "contacts-deb-9" / "lab.yaml"
    path.write_text(FAKE_LAB.replace("module: contacts", "module: compta"), encoding="utf-8")
    with pytest.raises(ValueError, match="module"):
        load_catalog(content_dir)


def test_catalog_lists_labs_by_module(labs_client, make_user):
    make_user()
    login(labs_client)
    assert [lab["id"] for lab in labs_client.get("/labs?module=contacts").json()] == ["contacts-deb-9"]
    assert labs_client.get("/labs?module=crm").json() == []


# --- Cycle de vie ---------------------------------------------------------------------------------------------


def test_start_lab_runs_in_background_and_exposes_credentials(labs_client, make_user, backend):
    make_user()
    csrf = login(labs_client)
    response = _start(labs_client, csrf)
    assert response.status_code == 202
    assert response.json()["status"] == "starting"

    current = labs_client.get("/labs/sessions/current").json()
    assert current["status"] == "running"
    assert current["url"].startswith("http://lab_")
    assert current["consultant"] == {"login": "consultant", "password": "mdp-du-lab"}
    assert len(backend.started) == 1


def test_lab_secrets_are_encrypted_at_rest(labs_client, make_user, db):
    make_user()
    _start(labs_client, login(labs_client))
    session = db.scalar(select(LabSession))
    assert session.secrets and "mdp-du-lab" not in session.secrets


def test_only_one_active_lab_per_learner(labs_client, make_user):
    make_user()
    csrf = login(labs_client)
    _start(labs_client, csrf)
    assert _start(labs_client, csrf).status_code == 409


def test_capacity_limit(labs_client, make_user):
    for i in range(2):
        make_user(email=f"a{i}@academy-demo.ci")
        _start(labs_client, login(labs_client, f"a{i}@academy-demo.ci"))
        labs_client.cookies.clear()
    make_user(email="c@academy-demo.ci")
    assert _start(labs_client, login(labs_client, "c@academy-demo.ci")).status_code == 503


def test_failed_start_is_cleaned_up(labs_client, make_user, backend, db):
    make_user()
    backend.state.fail_start = True
    session_id = _start(labs_client, login(labs_client)).json()["id"]
    assert labs_client.get("/labs/sessions/current").status_code == 404  # plus de session active
    session = db.get(LabSession, uuid.UUID(session_id))
    assert session.status == "failed"
    assert "Docker" not in session.error  # message générique pour l'apprenant
    assert backend.stopped == [session.name]  # nettoyage tenté


def test_stop_lab_clears_credentials(labs_client, make_user, backend, db):
    make_user()
    csrf = login(labs_client)
    session_id = _start(labs_client, csrf).json()["id"]
    assert labs_client.delete(f"/labs/sessions/{session_id}", headers={"X-CSRF-Token": csrf}).status_code == 204
    session = db.get(LabSession, uuid.UUID(session_id))
    db.refresh(session)
    assert session.status == "stopped" and session.secrets is None
    assert backend.stopped == [session.name]


def test_idle_labs_are_stopped(labs_client, make_user, backend, clock):
    make_user()
    csrf = login(labs_client)
    _start(labs_client, csrf)
    clock.advance(minutes=31)
    labs_client.post("/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert labs_client.get("/labs/sessions/current").status_code == 404
    assert len(backend.stopped) == 1


def test_lost_lab_is_closed_instead_of_showing_a_dead_link(labs_client, make_user, backend, db):
    """Docker redémarré et lab irrécupérable : la session est close, l'apprenant peut en démarrer un autre."""
    make_user()
    csrf = login(labs_client)
    session_id = _start(labs_client, csrf).json()["id"]
    backend.state.alive = False
    assert labs_client.get("/labs/sessions/current").status_code == 404
    session = db.get(LabSession, uuid.UUID(session_id))
    db.refresh(session)
    assert session.status == "stopped" and "inattendue" in session.error
    assert _check(labs_client, csrf, session_id).status_code == 409
    backend.state.alive = True
    assert _start(labs_client, csrf).status_code == 202  # nouveau lab possible


def test_restarted_lab_is_kept(labs_client, make_user, backend):
    make_user()
    csrf = login(labs_client)
    session_id = _start(labs_client, csrf).json()["id"]
    assert labs_client.get("/labs/sessions/current").json()["status"] == "running"
    assert backend.checked_alive  # l'état réel du conteneur a été vérifié
    assert _check(labs_client, csrf, session_id).status_code == 200


def test_reconcile_closes_lost_labs_at_startup(labs_client, make_user, backend, db):
    from app.labs import service

    make_user()
    _start(labs_client, login(labs_client))
    backend.state.alive = False
    assert service.reconcile(db, backend) == 1
    assert db.scalar(select(LabSession)).status == "stopped"


# --- Correction et XP -----------------------------------------------------------------------------------------


def test_check_awards_xp_once_with_sla_bonus(labs_client, make_user, backend, db):
    user = make_user()
    csrf = login(labs_client)
    session_id = _start(labs_client, csrf).json()["id"]

    first = _check(labs_client, csrf, session_id).json()
    assert first["passed"] is False and first["xp_awarded"] == 0
    assert [r["passed"] for r in first["results"]] == [False, True]

    backend.state.solved = True
    second = _check(labs_client, csrf, session_id).json()
    assert second["passed"] is True
    assert second["xp_awarded"] == 345  # 300 XP + 15 % : résolu dans le SLA de 40 min

    third = _check(labs_client, csrf, session_id).json()
    assert third["xp_awarded"] == 0
    db.refresh(user)
    assert user.xp == 345
    assert labs_client.get("/labs/sessions/current").json()["last_attempt"]["passed"] is True


def test_no_sla_bonus_after_the_deadline(labs_client, make_user, backend, clock):
    make_user()
    csrf = login(labs_client)
    session_id = _start(labs_client, csrf).json()["id"]
    for _ in range(3):  # 45 min de travail, page du lab ouverte (pas d'arrêt pour inactivité)
        clock.advance(minutes=15)
        csrf = labs_client.post("/auth/refresh", headers={"X-CSRF-Token": csrf}).json()["csrf_token"]
        labs_client.get("/labs/sessions/current")
    backend.state.solved = True
    assert _check(labs_client, csrf, session_id).json()["xp_awarded"] == 300


def test_crashing_check_fails_without_leaking(labs_client, make_user, backend):
    make_user()
    csrf = login(labs_client)
    session_id = _start(labs_client, csrf).json()["id"]
    backend.state.solved, backend.state.crash = True, True
    body = _check(labs_client, csrf, session_id).json()
    assert body["passed"] is False
    assert "/srv/secret" not in str(body)


def test_another_learner_cannot_touch_my_lab(labs_client, make_user):
    make_user()
    session_id = _start(labs_client, login(labs_client)).json()["id"]
    labs_client.cookies.clear()
    make_user(email="intrus@academy-demo.ci")
    csrf = login(labs_client, "intrus@academy-demo.ci")
    assert _check(labs_client, csrf, session_id).status_code == 404
    assert labs_client.delete(f"/labs/sessions/{session_id}", headers={"X-CSRF-Token": csrf}).status_code == 404


def test_lab_routes_require_csrf_and_session(labs_client, make_user):
    assert labs_client.get("/labs").status_code == 401
    make_user()
    login(labs_client)
    assert labs_client.post("/labs/contacts-deb-9/sessions").status_code == 403


# --- Bout en bout réel (Docker) --------------------------------------------------------------------------------


@pytest.mark.skipif(os.environ.get("ACADEMY_DOCKER_TESTS") != "1", reason="test Docker réel désactivé")
def test_docker_contacts_lab_end_to_end(app, settings, clock):
    """Vrai lab : Odoo 19 dans Docker, correction par JSON-2, résolution, XP, arrêt."""
    from dotenv import dotenv_values

    from app.labs import crypto
    from app.labs.docker_backend import DockerLabBackend
    from app.security import hash_password

    env = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
    real = settings.model_copy(
        update={
            "content_dir": REPO_CONTENT,
            "docker_host": env["ACADEMY_DOCKER_HOST"],
            "labs_db_password": env["ACADEMY_LABS_DB_PASSWORD"],
        }
    )
    backend = DockerLabBackend(real)
    application = create_app(real, engine=app.state.engine, lab_backend=backend)
    application.dependency_overrides = app.dependency_overrides
    client = TestClient(application, base_url="https://testserver")

    with application.state.sessionmaker() as db:
        user = User(email="e2e@academy-demo.ci", password_hash=hash_password(PASSWORD), display_name="E2E")
        user.created_at = clock.now
        db.add(user)
        db.commit()
    csrf = login(client, "e2e@academy-demo.ci")
    session_id = _start(client, csrf, "contacts-deb-1").json()["id"]
    try:
        current = client.get("/labs/sessions/current").json()
        assert current["status"] == "running", current
        assert _check(client, csrf, session_id).json()["passed"] is False

        with application.state.sessionmaker() as db:
            session = db.get(LabSession, uuid.UUID(session_id))
            name, keys = session.name, crypto.decrypt(real.secret_key, session.secrets)["api_keys"]
        odoo = backend.client(name, keys["__admin__"])
        partner = "res.partner"
        lagune = [p["id"] for p in odoo.search_read(partner, [("name", "ilike", "lagune")], ["id"])]
        wizard = odoo.call(
            "base.partner.merge.automatic.wizard",
            "create",
            vals_list=[{"partner_ids": [(6, 0, lagune)], "dst_partner_id": lagune[0]}],
        )
        odoo.call("base.partner.merge.automatic.wizard", "action_merge", ids=wizard)
        kone = odoo.search_read(partner, [("name", "=", "Koné & Fils")], ["id"])[0]["id"]
        ibrahim = odoo.search_read(partner, [("name", "=", "Ibrahim Koné")], ["id"])[0]["id"]
        odoo.call(partner, "write", ids=[ibrahim], vals={"parent_id": kone, "function": "Responsable achats"})
        odoo.call(partner, "create", vals_list=[{"parent_id": kone, "type": "delivery", "name": "Entrepôt Vridi"}])
        tag = odoo.call("res.partner.category", "create", vals_list=[{"name": "Client grossiste"}])[0]
        lagune_id = odoo.search_read(partner, [("name", "ilike", "lagune")], ["id"])[0]["id"]
        odoo.call(partner, "write", ids=[kone, lagune_id], vals={"category_id": [(4, tag)]})
        old = odoo.search_read(partner, [("name", "=", "Ancien Fournisseur Plateau")], ["id"])[0]["id"]
        odoo.call(partner, "action_archive", ids=[old])
        odoo.close()

        result = _check(client, csrf, session_id).json()
        assert result["passed"] is True, result
        assert result["xp_awarded"] == 345
    finally:
        assert client.delete(f"/labs/sessions/{session_id}", headers={"X-CSRF-Token": csrf}).status_code == 204
    # Seules la base, le rôle et le conteneur de CETTE session doivent avoir disparu (d'autres labs peuvent
    # tourner en même temps).
    assert not backend._database_exists(name)
    assert backend._psql(f"SELECT count(*) FROM pg_roles WHERE rolname = '{name}'") == "0"  # noqa: S608
    assert not backend.docker.containers.list(all=True, filters={"name": f"^{name}$"})
