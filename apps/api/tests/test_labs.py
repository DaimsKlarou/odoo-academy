"""Labs : catalogue, cycle de vie des sessions, correction, XP, sécurité.

Les tests unitaires utilisent un moteur simulé. Le test de bout en bout réel (Docker, Odoo, proxy) est lancé avec :
    ACADEMY_DOCKER_TESTS=1 uv run pytest tests/test_labs.py -k docker
"""

import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.academie import load_courses
from app.labs.catalog import load_catalog
from app.labs.docker_backend import StartedLab
from app.main import create_app
from app.models import LabSession, LessonProgress, User
from tests.conftest import PASSWORD, login

REPO_CONTENT = Path(__file__).resolve().parents[3] / "content"

FAKE_LAB = """
id: contacts-deb-9
module: contacts
niveau: debutant
cible: Stg
titre: Lab de test
xp: 300
odoo_modules: [contacts]
versions: [17, 19]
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


FAKE_LESSON = """
id: contacts-9{n}
module: contacts
niveau: debutant
cible: Stg
ordre: {n}
titre: Leçon de test {n}
duree_minutes: 5
xp: 10
lab: contacts-deb-9
contenu: |
  Cours de test
questions:
  - id: q1
    enonce: Question ?
    choix: [A, B]
    reponse: 0
"""

ALL_VERSIONS = ("17", "18", "19")


def unlock_course(db, user, courses, module="contacts", versions=ALL_VERSIONS):
    """Cours terminé : toutes les leçons du module validées (c'est aussi ce que fait la réussite du test de niveau)."""
    for lesson in courses.module_lessons(module):
        for version in versions:
            db.add(
                LessonProgress(
                    user_id=user.id,
                    lesson_id=lesson.id,
                    odoo_version=version,
                    best_score=100,
                    validated_at=datetime(2026, 1, 1, tzinfo=UTC),
                    xp_awarded=0,
                )
            )
    db.commit()


class FakeClient(SimpleNamespace):
    def close(self):
        pass


class FakeBackend:
    def __init__(self):
        self.state = SimpleNamespace(
            solved=False, crash=False, fail_start=False, alive=True, http_activity=False, host_memory_mb=8192
        )
        self.started: list[str] = []
        self.stopped: list[str] = []
        self.hibernated: list[str] = []
        self.checked_alive: list[str] = []
        self.versions_started: list[str] = []
        self.langs_started: list[str] = []
        self.client_langs: list[str | None] = []
        self.containers: set[str] = set()  # conteneurs de labs présents sur la « machine » (orphelins compris)
        self.resources: set[str] = set()  # bases et rôles de labs présents

    def ensure_running(self, name):
        self.checked_alive.append(name)
        return self.state.alive

    def hibernate(self, name):
        self.hibernated.append(name)

    def has_http_activity(self, name, since):
        return self.state.http_activity

    def list_lab_containers(self):
        return set(self.containers) | (set(self.started) - set(self.stopped))

    def list_lab_resources(self):
        return set(self.resources)

    def host_memory_mb(self):
        return self.state.host_memory_mb

    def start(self, lab, name, version, on_phase=None, lang="fr_FR"):
        self.versions_started.append(version)
        self.langs_started.append(lang)
        for phase in ("copie", "personnalisation", "demarrage"):
            if on_phase:
                on_phase(phase)
        if self.state.fail_start:
            raise RuntimeError("Docker indisponible")
        self.started.append(name)
        return StartedLab(
            url=f"http://{name}.labs.localhost:8090",
            host=f"{name}.labs.localhost",
            secrets={
                "consultant": {"login": "consultant", "password": "mdp-du-lab"},
                "api_keys": {"__admin__": "k"},
                "lang": lang,
            },
        )

    def stop(self, name):
        self.stopped.append(name)
        self.containers.discard(name)
        self.resources.discard(name)

    def logs(self, name, lines=200):
        return [f"INFO {name} odoo.service.server: HTTP service running"]

    def client(self, name, api_key, version="19", login="consultant", lang=None):
        self.client_langs.append(lang)
        return FakeClient(solved=self.state.solved, crash=self.state.crash)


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
    return tmp_path


@pytest.fixture
def make_user(make_user, db, content_dir):
    """Apprenants de ces tests : cours de contacts terminé (donc lab débloqué), sauf `unlocked=False`."""
    courses = load_courses(content_dir)

    def _make(*args, unlocked=True, **kwargs):
        user = make_user(*args, **kwargs)
        if unlocked:
            unlock_course(db, user, courses)
        return user

    return _make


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
    assert lab.versions == ("17", "18", "19")
    assert lab.template_name("17").startswith("tpl_contacts_deb_1_v17_")
    assert lab.template_name("17") != lab.template_name("19")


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


# --- Déblocage par le cours ou le test de niveau ----------------------------------------------------------------


def test_labs_stay_locked_until_the_course_is_done(labs_client, make_user, backend):
    make_user(unlocked=False)
    csrf = login(labs_client)
    assert labs_client.get("/labs").json() == []  # un lab verrouillé n'apparaît pas
    for response in (
        labs_client.get("/labs/contacts-deb-9"),  # ni par son adresse
        _prepare(labs_client, csrf),
        _start(labs_client, csrf),
    ):
        assert response.status_code == 403 and "cours" in response.json()["detail"]
    assert backend.started == []
    assert labs_client.get("/labs/sessions/current").status_code == 404


def test_a_half_finished_course_does_not_unlock_the_lab(labs_client, make_user, db, content_dir):
    user = make_user(unlocked=False)
    csrf = login(labs_client)
    first, second = load_courses(content_dir).module_lessons("contacts")
    db.add(LessonProgress(user_id=user.id, lesson_id=first.id, odoo_version="19", best_score=100, xp_awarded=0,
                          validated_at=datetime(2026, 1, 1, tzinfo=UTC)))  # fmt: skip
    db.add(LessonProgress(user_id=user.id, lesson_id=second.id, odoo_version="19", best_score=40, xp_awarded=0))
    db.commit()  # deuxième leçon lue mais non validée
    assert labs_client.get("/labs").json() == []
    assert _start(labs_client, csrf).status_code == 403
    row = db.get(LessonProgress, (user.id, second.id, "19"))
    row.validated_at = datetime(2026, 1, 2, tzinfo=UTC)
    db.commit()
    assert [lab["id"] for lab in labs_client.get("/labs").json()] == ["contacts-deb-9"]
    assert _start(labs_client, csrf).status_code == 202


def test_course_progress_counts_per_odoo_version(labs_client, make_user, db, content_dir):
    user = make_user(unlocked=False)
    unlock_course(db, user, load_courses(content_dir), versions=("19",))
    csrf = login(labs_client)
    _set_version(labs_client, csrf, "17")  # cours terminé en 19 seulement
    assert labs_client.get("/labs").json() == []
    assert _start(labs_client, csrf).status_code == 403
    _set_version(labs_client, csrf, "19")
    assert _start(labs_client, csrf).status_code == 202


def test_a_prepared_or_running_lab_cannot_be_reached_by_another_locked_learner(labs_client, make_user):
    make_user("a@academy-demo.ci")
    make_user("b@academy-demo.ci", unlocked=False)
    csrf_a = login(labs_client, "a@academy-demo.ci")
    session_id = _start(labs_client, csrf_a).json()["id"]
    labs_client.cookies.clear()
    csrf_b = login(labs_client, "b@academy-demo.ci")
    assert _check(labs_client, csrf_b, session_id).status_code == 404
    assert _start(labs_client, csrf_b).status_code == 403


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


def test_full_platform_queues_instead_of_refusing(labs_client, make_user, backend):
    for i in range(2):
        make_user(email=f"a{i}@academy-demo.ci")
        _start(labs_client, login(labs_client, f"a{i}@academy-demo.ci"))
        labs_client.cookies.clear()
    make_user(email="c@academy-demo.ci")
    response = _start(labs_client, login(labs_client, "c@academy-demo.ci"))
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "queued" and body["queue_position"] == 1 and body["queue_size"] == 1
    assert body["url"] is None and len(backend.started) == 2  # rien n'est démarré pour lui


def test_queue_has_a_maximum_size(labs_client, make_user):
    labs_client.app.state.settings.labs_queue_max = 1
    for i in range(4):
        make_user(email=f"a{i}@academy-demo.ci")
    codes = []
    for i in range(4):
        codes.append(_start(labs_client, login(labs_client, f"a{i}@academy-demo.ci")).status_code)
        labs_client.cookies.clear()
    assert codes == [202, 202, 202, 503]  # 2 places + 1 en file, le quatrième est refusé : plateforme saturée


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
    backend.state.http_activity = True  # l'apprenant travaille dans Odoo : requêtes HTTP régulières
    for _ in range(3):  # 45 min de travail (pas d'arrêt pour inactivité)
        clock.advance(minutes=15)
        csrf = labs_client.post("/auth/refresh", headers={"X-CSRF-Token": csrf}).json()["csrf_token"]
        _maintenance(labs_client, clock)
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
        unlock_course(db, user, application.state.courses)  # le cours de contacts est terminé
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


# --- Versions d'Odoo ------------------------------------------------------------------------------------------

PROFILE = {
    "version": "17",
    "objectif": "certification",
    "poste": "consultant",
    "niveaux": {"odoo": "debutant", "python": "aucun", "sql": "aucun", "linux": "aucun"},
    "modules_prioritaires": ["ventes"],
    "secteur": "distribution",
    "minutes_par_jour": 45,
}


def _set_version(client, csrf, version):
    response = client.put("/me/profile", json={**PROFILE, "version": version}, headers={"X-CSRF-Token": csrf})
    assert response.status_code == 200, response.text


def test_lab_runs_on_the_learner_version(labs_client, make_user, backend, db):
    make_user()
    csrf = login(labs_client)
    _set_version(labs_client, csrf, "17")
    session = _start(labs_client, csrf).json()
    assert session["odoo_version"] == "17"
    assert backend.versions_started == ["17"]


def test_catalog_hides_labs_of_other_versions(labs_client, make_user):
    make_user()
    csrf = login(labs_client)
    _set_version(labs_client, csrf, "18")  # le lab de test n'existe qu'en 17 et 19
    assert labs_client.get("/labs").json() == []
    assert _start(labs_client, csrf).status_code == 404
    _set_version(labs_client, csrf, "19")
    assert [lab["id"] for lab in labs_client.get("/labs").json()] == ["contacts-deb-9"]


def test_without_profile_the_latest_version_is_used(labs_client, make_user, backend):
    make_user()
    _start(labs_client, login(labs_client))
    assert backend.versions_started == ["19"]


# --- Langue d'Odoo dans les labs -----------------------------------------------------------------------------


def test_labs_start_in_french_by_default(labs_client, make_user, backend):
    make_user()
    csrf = login(labs_client)
    assert labs_client.get("/me").json()["lab_lang"] == "fr_FR"
    _start(labs_client, csrf)
    assert backend.langs_started == ["fr_FR"]


def test_labs_follow_the_learner_language_and_grade_in_it(labs_client, make_user, backend):
    make_user()
    csrf = login(labs_client)
    saved = labs_client.patch("/me/preferences", json={"lab_lang": "en_US"}, headers={"X-CSRF-Token": csrf})
    assert saved.status_code == 200 and saved.json()["lab_lang"] == "en_US"
    session_id = _start(labs_client, csrf).json()["id"]
    assert backend.langs_started == ["en_US"]
    _check(labs_client, csrf, session_id)
    assert backend.client_langs and set(backend.client_langs) == {"en_US"}


def test_unknown_lab_language_is_refused(labs_client, make_user):
    make_user()
    csrf = login(labs_client)
    refused = labs_client.patch("/me/preferences", json={"lab_lang": "de_DE"}, headers={"X-CSRF-Token": csrf})
    assert refused.status_code == 422
    assert labs_client.get("/me").json()["lab_lang"] == "fr_FR"


def test_xp_is_earned_once_per_version(labs_client, make_user, backend, db):
    user = make_user()
    csrf = login(labs_client)
    backend.state.solved = True
    for version in ("17", "19"):
        _set_version(labs_client, csrf, version)
        session_id = _start(labs_client, csrf).json()["id"]
        assert _check(labs_client, csrf, session_id).json()["xp_awarded"] == 345
        labs_client.delete(f"/labs/sessions/{session_id}", headers={"X-CSRF-Token": csrf})
    db.refresh(user)
    assert user.xp == 690  # le même lab, réussi en 17 puis en 19


# --- Préchargement --------------------------------------------------------------------------------------------


def _prepare(client, csrf, lab_id="contacts-deb-9"):
    return client.post(f"/labs/{lab_id}/prepare", headers={"X-CSRF-Token": csrf})


def test_prepared_lab_is_claimed_instantly_on_start(labs_client, make_user, backend, clock):
    make_user()
    csrf = login(labs_client)
    prepared = _prepare(labs_client, csrf)
    assert prepared.status_code == 202
    assert prepared.json()["claimed"] is False
    current = labs_client.get("/labs/sessions/current").json()
    assert current["status"] == "running" and current["phase"] == "pret"

    clock.advance(minutes=5)  # l'apprenant lit le ticket
    started = _start(labs_client, csrf)
    assert started.status_code == 202
    body = started.json()
    assert body["claimed"] is True and body["status"] == "running"  # accès immédiat
    assert body["id"] == prepared.json()["id"]
    assert len(backend.started) == 1  # aucun second démarrage
    assert body["created_at"].startswith("2026-11-30T10:05")  # le SLA démarre à l'ouverture, pas à la préparation


def test_preparing_twice_does_not_start_twice(labs_client, make_user, backend):
    make_user()
    csrf = login(labs_client)
    first = _prepare(labs_client, csrf).json()
    second = _prepare(labs_client, csrf).json()
    assert first["id"] == second["id"]
    assert len(backend.started) == 1


def test_unclaimed_lab_is_released_after_ten_minutes(labs_client, make_user, backend, clock):
    make_user()
    csrf = login(labs_client)
    _prepare(labs_client, csrf)
    clock.advance(minutes=11)
    csrf = labs_client.post("/auth/refresh", headers={"X-CSRF-Token": csrf}).json()["csrf_token"]
    assert labs_client.get("/labs/sessions/current").status_code == 404
    assert len(backend.stopped) == 1


def test_preparation_never_interrupts_an_open_lab(labs_client, make_user, backend, content_dir):
    make_user()
    csrf = login(labs_client)
    _start(labs_client, csrf)  # lab ouvert, en cours
    other = content_dir / "labs" / "contacts-deb-8"
    other.mkdir()
    for name in ("lab.yaml", "seed.py", "check.py"):
        text = (content_dir / "labs" / "contacts-deb-9" / name).read_text(encoding="utf-8")
        (other / name).write_text(text.replace("contacts-deb-9", "contacts-deb-8"), encoding="utf-8")
    labs_client.app.state.lab_catalog = load_catalog(content_dir)
    assert _prepare(labs_client, csrf, "contacts-deb-8").status_code == 204
    assert backend.stopped == []


def test_completed_lab_makes_way_for_the_next_one(labs_client, make_user, backend, content_dir):
    make_user()
    csrf = login(labs_client)
    session_id = _start(labs_client, csrf).json()["id"]
    backend.state.solved = True
    assert _check(labs_client, csrf, session_id).json()["passed"] is True
    other = content_dir / "labs" / "contacts-deb-8"
    other.mkdir()
    for name in ("lab.yaml", "seed.py", "check.py"):
        text = (content_dir / "labs" / "contacts-deb-9" / name).read_text(encoding="utf-8")
        (other / name).write_text(text.replace("contacts-deb-9", "contacts-deb-8"), encoding="utf-8")
    labs_client.app.state.lab_catalog = load_catalog(content_dir)
    assert _prepare(labs_client, csrf, "contacts-deb-8").status_code == 202  # le lab réussi laisse sa place
    assert len(backend.stopped) == 1


def test_lab_logs_are_private(labs_client, make_user):
    make_user()
    session_id = _start(labs_client, login(labs_client)).json()["id"]
    lines = labs_client.get(f"/labs/sessions/{session_id}/logs").json()["lines"]
    assert lines and "HTTP service running" in lines[0]
    labs_client.cookies.clear()
    make_user(email="autre@academy-demo.ci")
    login(labs_client, "autre@academy-demo.ci")
    assert labs_client.get(f"/labs/sessions/{session_id}/logs").status_code == 404


def test_logs_of_a_lab_being_removed_are_empty():
    """Lab arrêté pendant que le terminal lit son journal : liste vide, pas d'erreur 500."""
    import requests
    from docker.errors import APIError

    from app.labs.docker_backend import DockerLabBackend

    def removing(**_kwargs):
        response = requests.Response()
        response.status_code = 409
        raise APIError("can not get logs from container which is dead or marked for removal", response=response)

    backend = DockerLabBackend.__new__(DockerLabBackend)
    backend.docker = SimpleNamespace(containers=SimpleNamespace(get=lambda name: SimpleNamespace(logs=removing)))
    assert backend.logs("lab_0123456789") == []


def test_docker_down_gives_a_503_not_a_500(app, make_user, db):
    from docker.errors import DockerException
    from fastapi.testclient import TestClient

    from tests.conftest import login

    def boom():
        raise DockerException("Error while fetching server API version: Connection refused")

    app.state.lab_backend = boom
    client = TestClient(app, base_url="https://testserver", raise_server_exceptions=False)
    unlock_course(db, make_user(unlocked=False), app.state.courses)  # vrais cours du dépôt : contacts terminé
    csrf = login(client)
    response = client.post("/labs/contacts-deb-1/sessions", headers={"X-CSRF-Token": csrf})
    assert response.status_code == 503 and "indisponible" in response.json()["detail"]


# --- File d'attente, veille, nettoyage automatique et capacité ----------------------------------------------------


def _maintenance(client, clock) -> dict:
    """Un passage du nettoyage automatique, comme la boucle de l'API (démarrages exécutés tout de suite)."""
    from app.labs import service

    app = client.app
    state = getattr(app.state, "test_janitor", None) or service.JanitorState()
    app.state.test_janitor = state
    return service.maintenance(
        app.state.sessionmaker, app.state.settings, app.state.lab_backend(), app.state.lab_catalog, state, clock.now,
        spawn=lambda fn, *args: fn(*args),
    )  # fmt: skip


def _refresh(client, csrf) -> str:
    return client.post("/auth/refresh", headers={"X-CSRF-Token": csrf}).json()["csrf_token"]


def test_queue_advances_when_a_lab_stops(labs_client, make_user, backend, monkeypatch):
    from app.labs import service

    monkeypatch.setattr(service, "_spawn", lambda fn, *args: fn(*args))  # le démarrage s'exécute tout de suite
    ids = []
    for i in range(3):
        make_user(email=f"a{i}@academy-demo.ci")
        ids.append(_start(labs_client, login(labs_client, f"a{i}@academy-demo.ci")).json())
        labs_client.cookies.clear()
    assert [s["status"] for s in ids] == ["starting", "starting", "queued"]  # réponse avant la fin du démarrage
    csrf = login(labs_client, "a0@academy-demo.ci")
    labs_client.delete(f"/labs/sessions/{ids[0]['id']}", headers={"X-CSRF-Token": csrf})  # libère une place
    labs_client.cookies.clear()
    login(labs_client, "a2@academy-demo.ci")
    assert labs_client.get("/labs/sessions/current").json()["status"] == "running"  # promu sans rien faire
    assert len(backend.started) == 3


def test_idle_lab_sleeps_then_resumes(labs_client, make_user, backend, clock):
    make_user()
    csrf = login(labs_client)
    session_id = _start(labs_client, csrf).json()["id"]
    clock.advance(minutes=11)
    assert _maintenance(labs_client, clock)["veille"] == 1
    csrf = _refresh(labs_client, csrf)
    current = labs_client.get("/labs/sessions/current").json()
    assert current["status"] == "sleeping" and current["url"] is None and current["idle_deadline"]
    assert len(backend.hibernated) == 1
    resumed = labs_client.post(f"/labs/sessions/{session_id}/resume", headers={"X-CSRF-Token": csrf})
    assert resumed.status_code == 200
    assert labs_client.get("/labs/sessions/current").json()["status"] == "running"  # base conservée : reprise
    assert backend.checked_alive and backend.stopped == []


def test_resume_only_applies_to_sleeping_labs(labs_client, make_user):
    make_user()
    csrf = login(labs_client)
    session_id = _start(labs_client, csrf).json()["id"]
    response = labs_client.post(f"/labs/sessions/{session_id}/resume", headers={"X-CSRF-Token": csrf})
    assert response.status_code == 409


def test_start_on_a_sleeping_lab_resumes_it(labs_client, make_user, backend, clock):
    make_user()
    csrf = login(labs_client)
    session_id = _start(labs_client, csrf).json()["id"]
    clock.advance(minutes=11)
    _maintenance(labs_client, clock)
    csrf = _refresh(labs_client, csrf)
    body = _start(labs_client, csrf).json()
    assert body["id"] == session_id and len(backend.started) == 1  # pas de second lab : le même est repris


def test_passive_page_polling_does_not_keep_a_lab_alive(labs_client, make_user, backend, clock):
    """Un onglet oublié ouvert, sans le moindre trafic dans Odoo, ne garde plus le lab pendant des heures."""
    make_user()
    csrf = login(labs_client)
    _start(labs_client, csrf)
    for _ in range(6):  # 36 minutes, la page interroge le serveur toutes les 6 minutes
        clock.advance(minutes=6)
        csrf = _refresh(labs_client, csrf)
        _maintenance(labs_client, clock)
        labs_client.get("/labs/sessions/current")
    assert labs_client.get("/labs/sessions/current").status_code == 404
    assert len(backend.stopped) == 1  # détruit après 30 minutes sans activité


def test_real_traffic_keeps_a_lab_running(labs_client, make_user, backend, clock):
    make_user()
    csrf = login(labs_client)
    _start(labs_client, csrf)
    backend.state.http_activity = True  # l'apprenant travaille dans Odoo, éventuellement dans un autre onglet
    for _ in range(5):  # 50 minutes
        clock.advance(minutes=10)
        csrf = _refresh(labs_client, csrf)
        _maintenance(labs_client, clock)
    assert labs_client.get("/labs/sessions/current").json()["status"] == "running"
    assert backend.hibernated == [] and backend.stopped == []


def test_preloading_another_lab_never_destroys_a_sleeping_one(labs_client, make_user, backend, clock, content_dir):
    other = content_dir / "labs" / "contacts-deb-8"
    other.mkdir(parents=True)
    for name in ("lab.yaml", "seed.py", "check.py"):
        text = (content_dir / "labs" / "contacts-deb-9" / name).read_text(encoding="utf-8")
        (other / name).write_text(text.replace("contacts-deb-9", "contacts-deb-8"), encoding="utf-8")
    labs_client.app.state.lab_catalog.update(load_catalog(content_dir))
    make_user()
    csrf = login(labs_client)
    _start(labs_client, csrf)
    clock.advance(minutes=11)
    _maintenance(labs_client, clock)
    csrf = _refresh(labs_client, csrf)
    assert _prepare(labs_client, csrf, "contacts-deb-8").status_code == 204  # simple page vue : rien n'est détruit
    assert backend.stopped == []
    assert labs_client.get("/labs/sessions/current").json()["status"] == "sleeping"


def test_orphans_are_removed_only_after_the_grace_period(labs_client, make_user, backend, clock):
    make_user()
    legit = _start(labs_client, login(labs_client)).json()
    backend.containers.add("lab_aaaaaaaaaa")
    backend.resources.update({"lab_aaaaaaaaaa", "lab_bbbbbbbbbb"})  # un lab sans conteneur : base et rôle seuls
    assert _maintenance(labs_client, clock)["orphelins"] == 0 and backend.stopped == []  # premier constat
    clock.advance(minutes=16)
    assert _maintenance(labs_client, clock)["orphelins"] == 2
    assert set(backend.stopped) == {"lab_aaaaaaaaaa", "lab_bbbbbbbbbb"}  # le lab d'un apprenant n'est pas touché
    assert legit["id"]


def test_lost_start_is_marked_failed(labs_client, make_user, clock, db):
    """Démarrage perdu (API redémarrée en plein démarrage) : la session ne reste pas « starting » éternellement."""
    from app.labs import service

    user = make_user()
    app = labs_client.app
    session = service.create_session(db, app.state.settings, user, app.state.lab_catalog["contacts-deb-9"], clock.now)
    assert session.status == "starting"
    clock.advance(minutes=13)
    _maintenance(labs_client, clock)
    db.refresh(session)
    assert session.status == "failed" and "démarrer" in session.error


def test_queue_wait_has_a_timeout(labs_client, make_user, backend, clock, db):
    for i in range(3):
        make_user(email=f"a{i}@academy-demo.ci")
        queued_id = _start(labs_client, login(labs_client, f"a{i}@academy-demo.ci")).json()["id"]
        labs_client.cookies.clear()
    backend.state.http_activity = True  # les deux premiers travaillent : la place ne se libère pas
    clock.advance(minutes=16)
    _maintenance(labs_client, clock)
    session = db.get(LabSession, uuid.UUID(queued_id))
    db.refresh(session)
    assert session.status == "stopped" and "place" in session.error
    assert len(backend.started) == 2


def test_capacity_report_flags_an_oversized_configuration(labs_client, db, backend):
    from app.labs import service

    settings = labs_client.app.state.settings.model_copy(update={"labs_max_active": 3, "labs_memory": "1200m"})
    backend.state.host_memory_mb = 4096
    report = service.capacity_report(db, settings, backend)
    assert report["required_mb"] == 3 * 1200 + 900 and report["fits"] is False and report["safe_slots"] == 2
    assert settings.model_copy(update={"labs_memory": "2g"}).labs_memory_mb == 2048


def test_capacity_endpoint_is_reserved_to_staff(labs_client, make_user):
    from app.models import Role

    make_user(email="a@academy-demo.ci")
    login(labs_client, "a@academy-demo.ci")
    assert labs_client.get("/admin/labs/capacity").status_code == 403
    labs_client.cookies.clear()
    make_user(email="admin@academy-demo.ci", role=Role.ADMIN)
    login(labs_client, "admin@academy-demo.ci")
    report = labs_client.get("/admin/labs/capacity").json()
    assert report["slots_max"] == 2 and report["queued"] == 0 and report["fits"] is True


def test_stop_drops_the_database_even_when_the_proxy_is_down():
    """Régression : un proxy injoignable ne doit plus laisser de base orpheline (bug des bases « failed »)."""
    from docker.errors import NotFound

    from app.labs.docker_backend import DockerLabBackend, LabError

    calls: list[str] = []

    def absent(name):
        raise NotFound("absent")

    def proxy_down():
        raise LabError("proxy injoignable")

    backend = DockerLabBackend.__new__(DockerLabBackend)
    backend.docker = SimpleNamespace(containers=SimpleNamespace(get=absent))
    backend._psql = lambda sql, database="postgres": calls.append(sql) or ""
    backend.sync_proxy = proxy_down
    backend.stop("lab_0123456789")
    assert any("DROP DATABASE" in sql for sql in calls) and any("DROP ROLE" in sql for sql in calls)


def test_http_activity_ignores_the_message_bus():
    from app.labs.docker_backend import DockerLabBackend

    def logs_of(text: str):
        container = SimpleNamespace(logs=lambda **_kwargs: text.encode())
        backend = DockerLabBackend.__new__(DockerLabBackend)
        backend.docker = SimpleNamespace(containers=SimpleNamespace(get=lambda name: container))
        return backend

    line = (
        '2026-12-06 10:00:00,000 7 INFO lab_x werkzeug: 10.0.0.2 - - [06/Dec/2026 10:00:00] "{} HTTP/1.1" 200 - 1 0 0\n'
    )
    quiet = line.format("GET /websocket") + line.format("GET /bus/websocket_worker_bundle?v=1")
    assert logs_of(quiet).has_http_activity("lab_0123456789", 0) is False  # un onglet ouvert mais inactif
    assert logs_of(quiet + line.format("POST /web/dataset/call_kw/res.partner/web_search_read")).has_http_activity(
        "lab_0123456789", 0
    )


def test_admission_holds_under_a_burst_of_300_users():
    """Simulation : 300 apprenants lancent un lab en 1 minute sur 20 places, 2 démarrages à la fois."""
    from tests.simulation import simulate

    result = simulate(users=300, slots=20, parallel=2, window_minutes=1)
    assert result["served"] == 300 and result["rejected"] == 0
    assert result["max_slots_used"] <= 20 and result["max_starting"] <= 2  # jamais plus de places ni de démarrages
    assert result["fifo_violations"] == 0  # la file respecte l'ordre d'arrivée
    assert result["max_queue"] > 200


def test_saturated_platform_refuses_instead_of_growing_the_queue_forever():
    from tests.simulation import simulate

    result = simulate(users=100, slots=5, parallel=2, window_minutes=1, queue_max=10)
    assert result["served"] + result["rejected"] == 100 and result["rejected"] > 50
    assert result["max_queue"] <= 10 and result["max_slots_used"] <= 5


def test_interview_practice_labs_belong_to_the_required_modules():
    """L'épreuve pratique d'un entretien ouvre un lab : il doit être débloqué par les prérequis de l'entretien."""
    from app.entretiens import load_interviews

    catalog = load_catalog(REPO_CONTENT)
    for interview in load_interviews(REPO_CONTENT).values():
        assert catalog[interview.pratique_lab].module in interview.modules_requis


def test_every_module_has_a_beginner_lab_linked_from_its_lessons():
    from app.academie import load_courses
    from app.labs.catalog import MODULES, MODULES_TECHNIQUES, load_catalog

    catalog = load_catalog(REPO_CONTENT)
    courses = load_courses(REPO_CONTENT)
    # Un lab se débloque par le cours de son module : sans leçon, il ne s'ouvrirait jamais.
    for lab in catalog.values():
        if lab.kind == "lab":
            assert courses.module_lessons(lab.module), f"{lab.id} : le module {lab.module} n'a aucun cours"
    # Modules fonctionnels : un lab débutant obligatoire, relié à toutes les leçons.
    assert {lab.module for lab in catalog.values() if lab.module in MODULES} == set(MODULES)
    for module in MODULES:
        assert f"{module}-deb-1" in catalog
        lessons = courses.module_lessons(module)
        assert lessons and all(les.lab in catalog for les in lessons), f"{module} : leçon sans lab valide"
    # Cours techniques : lab facultatif, mais une leçon qui en cite un doit citer un lab existant de son cours.
    assert {lab.module for lab in catalog.values()} <= {*MODULES, *MODULES_TECHNIQUES}
    for lesson in courses.lessons.values():
        if lesson.module in MODULES_TECHNIQUES and lesson.lab:
            assert lesson.lab in catalog, f"{lesson.id} : lab inconnu {lesson.lab}"
            assert catalog[lesson.lab].module == lesson.module, f"{lesson.id} : lab d'un autre cours"
    assert all(lab.versions for lab in catalog.values() if lab.seed_mode == "rpc")


def test_lab_language_context_keeps_the_caller_choice():
    from app.labs.odoo_client import with_lang

    asked = {"domain": [], "context": {"active_test": False}}
    assert with_lang(asked, "fr_FR")["context"] == {"lang": "fr_FR", "active_test": False}
    assert asked["context"] == {"active_test": False}  # le dictionnaire du correcteur n'est jamais modifié
    assert with_lang({"context": {"lang": "en_US"}}, "fr_FR")["context"] == {"lang": "en_US"}
    assert with_lang({"domain": []}, None) == {"domain": []}
