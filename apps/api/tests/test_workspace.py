"""Espace de code des labs : règles de chemins et de limites, routes, droits, effets sur la veille et la correction.

Ces tests n'ont pas besoin de Docker (moteur simulé). L'installation réelle d'un module est éprouvée par
`scripts/prove_lab.py` et par le test Docker de tests/test_labs.py.
"""

import io
import tarfile
import time
import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.academie import load_courses
from app.labs import workspace
from app.labs.catalog import load_catalog
from app.labs.workspace import ApplyOutcome, WorkspaceBusy, WorkspaceError, WorkspaceFile
from app.main import create_app
from app.models import AuditEvent, LabSession
from tests.conftest import login
from tests.test_labs import FAKE_CHECK, FAKE_LAB, FAKE_LESSON, FakeBackend, unlock_course

MODULES = ("academy_demo",)

# --- Règles pures ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [
        "academy_demo/__manifest__.py",
        "academy_demo/models/devis.py",
        "academy_demo/security/ir.model.access.csv",
        "academy_demo/static/src/js/widget.js",
        "academy_demo/views/devis-views.xml",
    ],
)
def test_valid_paths_are_accepted(path):
    assert workspace.validate_path(path, MODULES) == path


@pytest.mark.parametrize(
    "path",
    [
        "",
        None,
        "__manifest__.py",  # pas dans un dossier de module
        "/etc/passwd",
        "academy_demo/../../etc/passwd",
        "academy_demo/..hidden.py",
        "academy_demo/.env.py",  # fichier caché
        "academy_demo/models/devis.py\n",  # retour à la ligne final : le « $ » d'une regex l'aurait laissé passer
        "academy_demo\\models\\devis.py",
        "academy_demo/mod els/devis.py",
        "academy_demo/models/devis.sh",  # extension hors liste blanche
        "academy_demo/models/devis",
        "academy_demo/__pycache__/devis.py",
        "academy_demo/a/b/c/d/e/f/g.py",  # trop profond
        "academy_demo/" + "x" * 200 + ".py",
        "Academy_Demo/models/devis.py",  # le nom d'un module est en minuscules
        "autre_module/models/devis.py",  # hors du module du lab
        "academy_demo/modèles/devis.py",
    ],
)
def test_dangerous_or_wrong_paths_are_refused(path):
    with pytest.raises(WorkspaceError):
        workspace.validate_path(path, MODULES)


def test_content_limits():
    assert workspace.encode_content("élève") == "élève".encode()
    for bad in (123, "a\x00b", "x" * (workspace.MAX_FILE_BYTES + 1), "\ud800"):
        with pytest.raises(WorkspaceError):
            workspace.encode_content(bad)
    with pytest.raises(WorkspaceError):
        workspace.decode_content(b"\xff\xfe\x00")


def test_quota_counts_files_and_bytes():
    files = {f"academy_demo/f{i}.py": 10 for i in range(workspace.MAX_FILES)}
    workspace.check_quota(files, "academy_demo/f0.py", 20)  # réécrire un fichier existant reste permis
    with pytest.raises(WorkspaceError, match="Trop de fichiers"):
        workspace.check_quota(files, "academy_demo/neuf.py", 1)
    big = {"academy_demo/a.py": workspace.MAX_TOTAL_BYTES - 5}
    with pytest.raises(WorkspaceError, match="Volume"):
        workspace.check_quota(big, "academy_demo/b.py", 10)


def test_tar_has_owner_real_date_and_parent_directories():
    archive = workspace.build_tar({"academy_demo/models/devis.py": b"x = 1\n"})
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        members = {m.name: m for m in tar.getmembers()}
    assert {"academy_demo", "academy_demo/models", "academy_demo/models/devis.py"} <= members.keys()
    file = members["academy_demo/models/devis.py"]
    assert (file.uid, file.gid, file.mode) == (workspace.OWNER_UID, workspace.OWNER_GID, 0o644)
    assert members["academy_demo/models"].isdir()
    # Date réelle : une date ancienne ferait croire valide l'ancien .pyc (Odoo garderait l'ancien code).
    assert abs(file.mtime - time.time()) < 5


def test_summary_keeps_errors_and_tracebacks_and_drops_information():
    raw = "\n".join(
        [
            "2026-12-12 10:00:00,100 12 INFO lab odoo.modules.loading: loading 1 modules",
            "2026-12-12 10:00:01,200 12 WARNING lab odoo.addons.academy_demo.models: pas de droits d'accès",
            "2026-12-12 10:00:02,300 12 ERROR lab odoo.modules.registry: Failed to load registry",
            "Traceback (most recent call last):",
            '  File "/mnt/extra-addons/academy_demo/models/devis.py", line 3',
            "SyntaxError: invalid syntax",
            "2026-12-12 10:00:03,400 12 INFO lab odoo.modules.loading: fini",
        ]
    )
    summary = workspace.summarize_output(raw)
    assert any("pas de droits" in line for line in summary)
    assert any("SyntaxError" in line for line in summary)
    assert not any("loading 1 modules" in line or "fini" in line for line in summary)
    assert workspace.has_fatal_error(raw) is False
    assert workspace.has_fatal_error("2026-12-12 10:00:02,300 12 CRITICAL lab odoo: Couldn't load module") is True


def test_traces_hide_odoo_frames_and_keep_the_learner_code():
    raw = "\n".join(
        [
            "2026-12-12 10:00:02,300 12 CRITICAL lab odoo.service.server: Failed to initialize database",
            "Traceback (most recent call last):",
            '  File "/usr/lib/python3/dist-packages/odoo/service/server.py", line 1582, in preload_registries',
            "    registry = Registry.new(dbname)",
            "               ^^^^^^^^^^^^^^^^^^^^",
            '  File "/mnt/extra-addons/academy_demo/models/devis.py", line 7, in total',
            "    return self.a / 0",
            '  File "/usr/lib/python3/dist-packages/odoo/orm/models.py", line 10, in other',
            "    pass",
            "ZeroDivisionError: division by zero",
        ]
    )
    summary = "\n".join(workspace.summarize_output(raw))
    assert "devis.py" in summary and "return self.a / 0" in summary and "ZeroDivisionError" in summary
    assert "dist-packages" not in summary and "Registry.new" not in summary


def test_a_very_long_trace_is_shortened_but_keeps_the_cause():
    head = "2026-12-12 10:00:02,300 12 ERROR lab odoo: boom"
    lines = [head, *[f"  ligne {i}" for i in range(500)], "ValueError: la cause"]
    summary = workspace.summarize_output("\n".join(lines))
    assert len(summary) <= 60 and summary[-1] == "ValueError: la cause" and "omises" in " ".join(summary)


# --- Bloc `workspace:` du catalogue ------------------------------------------------------------------------------


def _lab_dir(tmp_path, block: str, starter: dict[str, str] | None = None):
    lab = tmp_path / "labs" / "contacts-deb-9"
    lab.mkdir(parents=True)
    (lab / "lab.yaml").write_text(FAKE_LAB + block, encoding="utf-8")
    (lab / "seed.py").write_text("pass\n", encoding="utf-8")
    (lab / "check.py").write_text(FAKE_CHECK, encoding="utf-8")
    for name, content in (starter or {}).items():
        target = lab / "starter" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return tmp_path


def test_catalog_reads_the_workspace_block(tmp_path):
    content = _lab_dir(
        tmp_path,
        "workspace:\n  modules: [academy_demo]\n  starter: starter\n  ouvrir: academy_demo/__manifest__.py\n",
        {"academy_demo/__manifest__.py": "{}\n", "academy_demo/__init__.py": ""},
    )
    lab = load_catalog(content)["contacts-deb-9"]
    assert lab.workspace.modules == ("academy_demo",) and lab.workspace.default_file == "academy_demo/__manifest__.py"
    assert set(workspace.load_starter(lab.workspace.starter_dir, lab.workspace.modules)) == {
        "academy_demo/__manifest__.py",
        "academy_demo/__init__.py",
    }


@pytest.mark.parametrize(
    ("block", "starter", "message"),
    [
        ("workspace:\n  modules: []\n", None, "modules"),
        ("workspace:\n  modules: ['Bad Module']\n", None, "modules"),
        ("workspace:\n  modules: [academy_demo]\n  starter: ../..\n", None, "starter"),
        ("workspace:\n  modules: [academy_demo]\n  starter: absent\n", None, "starter"),
        ("workspace:\n  modules: [academy_demo]\n  ouvrir: autre/x.py\n", None, "ouvrir"),
        ("workspace:\n  modules: [academy_demo]\n  starter: starter\n", {"academy_demo/run.sh": "echo"}, "Extension"),
        ("workspace:\n  modules: [academy_demo]\n  starter: starter\n", {"autre_module/x.py": ""}, "module du lab"),
    ],
)
def test_catalog_refuses_an_invalid_workspace_block(tmp_path, block, starter, message):
    content = _lab_dir(tmp_path, block, starter)
    with pytest.raises(ValueError, match=message):
        load_catalog(content)


def test_catalog_refuses_a_symlink_in_the_starter(tmp_path):
    content = _lab_dir(
        tmp_path, "workspace:\n  modules: [academy_demo]\n  starter: starter\n", {"academy_demo/a.py": "x = 1\n"}
    )
    (content / "labs" / "contacts-deb-9" / "starter" / "academy_demo" / "lien.py").symlink_to("/etc/hostname")
    with pytest.raises(ValueError, match="fichiers ordinaires"):
        load_catalog(content)


# --- Routes ---------------------------------------------------------------------------------------------------------

WORKSPACE_BLOCK = """workspace:
  modules: [academy_demo]
  starter: starter
  ouvrir: academy_demo/__manifest__.py
"""

WORKSPACE_CHECK = """
def modele(ctx):
    source = ctx.files.read("academy_demo/models/devis.py")
    return source is not None and "_name" in source, "Modèle trouvé" if source else "Fichier absent"

def serveur(ctx):
    return ctx.http.get("/ping").status_code == 200, "Le contrôleur répond"

CHECKS = [("modele", "Le modèle est écrit", modele), ("serveur", "Le contrôleur répond", serveur)]
"""


class FakeHttp:
    def __init__(self):
        self.closed = False

    def get(self, path, **_):
        return SimpleNamespace(status_code=200, text="pong")

    def close(self):
        self.closed = True


class WorkspaceFakeBackend(FakeBackend):
    """Moteur simulé avec des fichiers en mémoire : mêmes règles de retour que DockerLabBackend."""

    def __init__(self):
        super().__init__()
        self.files: dict[str, dict[str, bytes]] = {}
        self.applied: list[tuple] = []
        self.busy = False
        self.apply_outcome = ApplyOutcome(True, 1.2, "Modifications appliquées", [])
        self.http_client = FakeHttp()

    def start(self, lab, name, version, on_phase=None, lang="fr_FR"):
        started = super().start(lab, name, version, on_phase, lang)
        starter = workspace.load_starter(lab.workspace.starter_dir, lab.workspace.modules) if lab.workspace else {}
        self.files[name] = dict(starter)
        return started

    def only_files(self) -> dict[str, bytes]:
        """Fichiers de l'unique lab démarré par le test."""
        return next(iter(self.files.values()))

    def workspace_list(self, name):
        return [WorkspaceFile(path, len(data)) for path, data in sorted(self.files.get(name, {}).items())]

    def workspace_read(self, name, path):
        return self.files.get(name, {}).get(path)

    def workspace_write(self, name, path, data):
        self.files.setdefault(name, {})[path] = data

    def workspace_delete(self, name, path):
        return self.files.get(name, {}).pop(path, None) is not None

    def workspace_apply(self, name, modules, version):
        if self.busy:
            raise WorkspaceBusy
        self.applied.append((name, modules, version))
        return self.apply_outcome

    def http(self, name):
        return self.http_client


@pytest.fixture
def content_dir(tmp_path):
    lab = tmp_path / "labs" / "contacts-deb-9"
    (lab / "starter" / "academy_demo").mkdir(parents=True)
    (lab / "lab.yaml").write_text(FAKE_LAB + WORKSPACE_BLOCK, encoding="utf-8")
    (lab / "seed.py").write_text("pass\n", encoding="utf-8")
    (lab / "check.py").write_text(WORKSPACE_CHECK, encoding="utf-8")
    (lab / "starter" / "academy_demo" / "__manifest__.py").write_text("{'name': 'Demo'}\n", encoding="utf-8")
    (lab / "starter" / "academy_demo" / "__init__.py").write_text("", encoding="utf-8")
    # Un second lab du même module, sans espace de code.
    plain = tmp_path / "labs" / "contacts-deb-8"
    plain.mkdir()
    (plain / "lab.yaml").write_text(FAKE_LAB.replace("contacts-deb-9", "contacts-deb-8"), encoding="utf-8")
    (plain / "seed.py").write_text("pass\n", encoding="utf-8")
    (plain / "check.py").write_text(FAKE_CHECK, encoding="utf-8")
    course = tmp_path / "cours" / "contacts"
    course.mkdir(parents=True)
    (course / "01-test.yaml").write_text(FAKE_LESSON.format(n=1), encoding="utf-8")
    return tmp_path


@pytest.fixture
def backend():
    return WorkspaceFakeBackend()


@pytest.fixture
def make_user(make_user, db, content_dir):
    courses = load_courses(content_dir)

    def _make(*args, **kwargs):
        user = make_user(*args, **kwargs)
        unlock_course(db, user, courses)
        return user

    return _make


@pytest.fixture
def labs_client(app, settings, content_dir, backend, clock):
    labs_settings = settings.model_copy(update={"content_dir": content_dir, "labs_max_active": 3})
    application = create_app(labs_settings, engine=app.state.engine, lab_backend=backend)
    application.dependency_overrides = app.dependency_overrides
    return TestClient(application, base_url="https://testserver")


def _open(client, csrf, lab_id="contacts-deb-9"):
    response = client.post(f"/labs/{lab_id}/sessions", headers={"X-CSRF-Token": csrf})
    assert response.status_code == 202, response.text
    return response.json()["id"]


def _url(session_id, tail=""):
    return f"/labs/sessions/{session_id}/workspace{tail}"


def _put(client, csrf, session_id, path, content):
    body = {"path": path, "content": content}
    return client.put(_url(session_id, "/file"), json=body, headers={"X-CSRF-Token": csrf})


def _delete(client, csrf, session_id, path):
    return client.delete(_url(session_id, "/file"), params={"path": path}, headers={"X-CSRF-Token": csrf})


def _apply(client, csrf, session_id):
    return client.post(_url(session_id, "/apply"), headers={"X-CSRF-Token": csrf})


@pytest.fixture
def lab(labs_client, make_user):
    make_user()
    csrf = login(labs_client)
    return labs_client, csrf, _open(labs_client, csrf)


def test_the_lab_card_announces_the_workspace(lab):
    client, _, _ = lab
    card = client.get("/labs/contacts-deb-9").json()
    assert card["workspace"] == {"modules": ["academy_demo"], "default_file": "academy_demo/__manifest__.py"}
    assert client.get("/labs/contacts-deb-8").json()["workspace"] is None


def test_starter_files_are_present_and_readable(lab):
    client, _, session_id = lab
    listing = client.get(_url(session_id)).json()
    assert [f["path"] for f in listing["files"]] == ["academy_demo/__init__.py", "academy_demo/__manifest__.py"]
    assert listing["modules"] == ["academy_demo"] and listing["default_file"] == "academy_demo/__manifest__.py"
    assert listing["max_files"] == workspace.MAX_FILES
    manifest = client.get(_url(session_id, "/file"), params={"path": "academy_demo/__manifest__.py"}).json()
    assert manifest["content"] == "{'name': 'Demo'}\n"
    assert client.get(_url(session_id, "/file"), params={"path": "academy_demo/absent.py"}).status_code == 404


def test_write_then_read_then_delete(lab):
    client, csrf, session_id = lab
    saved = _put(client, csrf, session_id, "academy_demo/models/devis.py", "_name = 'x'\n")
    assert saved.status_code == 200 and saved.json() == {"path": "academy_demo/models/devis.py", "size": 12}
    read = client.get(_url(session_id, "/file"), params={"path": "academy_demo/models/devis.py"})
    assert read.json()["content"] == "_name = 'x'\n"
    assert _delete(client, csrf, session_id, "academy_demo/models/devis.py").status_code == 204
    assert client.get(_url(session_id, "/file"), params={"path": "academy_demo/models/devis.py"}).status_code == 404


@pytest.mark.parametrize(
    ("path", "content"),
    [
        ("academy_demo/../x.py", "x"),
        ("/etc/passwd", "x"),
        ("autre_module/x.py", "x"),
        ("academy_demo/run.sh", "x"),
        ("academy_demo/.cache.py", "x"),
        ("academy_demo/big.py", "x" * (workspace.MAX_FILE_BYTES + 1)),
        ("academy_demo/nul.py", "a\x00b"),
    ],
)
def test_a_refused_write_changes_nothing(lab, backend, path, content):
    client, csrf, session_id = lab
    before = dict(backend.only_files())
    response = _put(client, csrf, session_id, path, content)
    assert response.status_code == 422 and isinstance(response.json()["detail"], str)
    assert backend.only_files() == before


def test_reading_a_forbidden_path_is_refused(lab):
    client, _, session_id = lab
    for path in ("../../etc/passwd", "academy_demo/../../etc/passwd", "/etc/passwd", "autre/x.py"):
        assert client.get(_url(session_id, "/file"), params={"path": path}).status_code == 422


def test_file_count_quota(lab, backend):
    client, csrf, session_id = lab
    files = backend.only_files()
    for i in range(workspace.MAX_FILES - len(files)):
        files[f"academy_demo/f{i}.py"] = b"x"
    refused = _put(client, csrf, session_id, "academy_demo/de_trop.py", "x")
    assert refused.status_code == 422 and "Trop de fichiers" in refused.json()["detail"]
    assert _put(client, csrf, session_id, "academy_demo/f0.py", "y").status_code == 200  # réécriture permise


def test_writes_need_the_csrf_token_and_a_session(lab):
    client, _, session_id = lab
    body = {"path": "academy_demo/x.py", "content": "x"}
    assert client.put(_url(session_id, "/file"), json=body).status_code == 403
    assert client.delete(_url(session_id, "/file"), params={"path": body["path"]}).status_code == 403
    assert client.post(_url(session_id, "/apply")).status_code == 403
    client.cookies.clear()
    assert client.get(_url(session_id)).status_code == 401


def test_another_learner_cannot_reach_the_workspace(lab, make_user):
    client, _, session_id = lab
    make_user("autre@academy-demo.ci")
    client.cookies.clear()
    csrf = login(client, "autre@academy-demo.ci")
    assert client.get(_url(session_id)).status_code == 404
    assert client.get(_url(session_id, "/file"), params={"path": "academy_demo/__init__.py"}).status_code == 404
    assert _put(client, csrf, session_id, "academy_demo/x.py", "x").status_code == 404
    assert _delete(client, csrf, session_id, "academy_demo/__init__.py").status_code == 404
    assert _apply(client, csrf, session_id).status_code == 404


def test_a_lab_without_workspace_has_no_routes(labs_client, make_user):
    make_user()
    csrf = login(labs_client)
    session_id = _open(labs_client, csrf, "contacts-deb-8")
    assert labs_client.get(_url(session_id)).status_code == 404
    assert _apply(labs_client, csrf, session_id).status_code == 404


def test_a_stopped_lab_refuses_the_workspace(lab):
    client, csrf, session_id = lab
    client.delete(f"/labs/sessions/{session_id}", headers={"X-CSRF-Token": csrf})
    assert client.get(_url(session_id)).status_code == 409
    assert _put(client, csrf, session_id, "academy_demo/x.py", "x").status_code == 409


def test_writing_code_keeps_the_lab_awake(lab, db, clock):
    client, csrf, session_id = lab
    session = db.get(LabSession, uuid.UUID(session_id))
    clock.advance(minutes=9)  # presque la veille (10 minutes sans activité)
    assert _put(client, csrf, session_id, "academy_demo/x.py", "x = 1\n").status_code == 200
    db.refresh(session)
    assert session.last_activity_at == clock.now
    clock.advance(minutes=5)
    assert _delete(client, csrf, session_id, "academy_demo/x.py").status_code == 204
    db.refresh(session)
    assert session.last_activity_at == clock.now


def test_writes_are_rate_limited(lab):
    client, csrf, session_id = lab
    for _ in range(120):
        assert _put(client, csrf, session_id, "academy_demo/x.py", "x").status_code == 200
    assert _put(client, csrf, session_id, "academy_demo/x.py", "x").status_code == 429


def test_apply_runs_on_the_lab_modules_and_is_audited(lab, backend, db):
    client, csrf, session_id = lab
    response = _apply(client, csrf, session_id)
    assert response.status_code == 200
    assert response.json() == {"ok": True, "seconds": 1.2, "summary": "Modifications appliquées", "output": []}
    name = next(iter(backend.files))
    assert backend.applied == [(name, ("academy_demo",), "19")]  # modules du lab, jamais ceux que fournirait le client
    event = db.query(AuditEvent).filter_by(event="lab_apply").one()
    assert event.detail == "contacts-deb-9 ok"  # ni code ni chemin dans le journal d'audit


def test_a_failed_apply_returns_the_errors_to_the_learner(lab, backend):
    client, csrf, session_id = lab
    backend.apply_outcome = ApplyOutcome(
        False, 3.0, "Le module n'a pas pu être installé. Le serveur n'a pas été modifié.", ["SyntaxError: x"]
    )
    response = _apply(client, csrf, session_id).json()
    assert response["ok"] is False and response["output"] == ["SyntaxError: x"]


def test_a_second_apply_while_one_runs_gets_409(lab, backend):
    client, csrf, session_id = lab
    backend.busy = True
    assert _apply(client, csrf, session_id).status_code == 409


def test_applies_are_rate_limited(lab, clock):
    client, csrf, session_id = lab
    for _ in range(30):
        assert _apply(client, csrf, session_id).status_code == 200
    assert _apply(client, csrf, session_id).status_code == 429
    clock.advance(minutes=11)
    assert _apply(client, csrf, session_id).status_code == 200


def test_grading_reads_the_learner_files_and_calls_the_server(lab, backend):
    client, csrf, session_id = lab

    def check():
        return client.post(f"/labs/sessions/{session_id}/check", headers={"X-CSRF-Token": csrf}).json()

    first = {r["code"]: r["passed"] for r in check()["results"]}
    assert first == {"modele": False, "serveur": True}  # fichier absent : « Fichier absent »
    _put(client, csrf, session_id, "academy_demo/models/devis.py", "class Devis:\n    _name = 'academy.devis'\n")
    after = check()
    assert all(r["passed"] for r in after["results"]) and after["passed"] is True
    assert backend.http_client.closed is True  # le client HTTP du correcteur est refermé


# --- Ordre des commandes de l'application (faux Docker, sans conteneur) ---------------------------------------


class ScriptedDocker:
    """Enregistre les commandes lancées dans le conteneur et répond selon un scénario."""

    def __init__(self, lock_free=True, side_process=(0, ""), installed=()):
        self.calls: list[str] = []
        self.lock_free = lock_free
        self.side_process = side_process
        self.installed = installed
        self.restarted = False

    def kind(self, command: list[str]) -> str:
        head = command[0]
        if head == "find" and "-mmin" in command:
            return "lock-cleanup"
        if head == "find" and "__pycache__" in command:
            return "purge"
        if head == "mkdir":
            return "lock"
        if head == "rmdir":
            return "unlock"
        return "side-process" if head == "sh" else head

    def exec_run(self, command):
        kind = self.kind(command)
        self.calls.append(kind)
        if kind == "lock":
            return SimpleNamespace(exit_code=0 if self.lock_free else 1, output=b"")
        if kind == "side-process":
            self.side_command = command[-1]
            code, text = self.side_process
            return SimpleNamespace(exit_code=code, output=text.encode())
        return SimpleNamespace(exit_code=0, output=b"")

    def restart(self, timeout=10):
        self.calls.append("restart")
        self.restarted = True

    def logs(self, tail=200):
        return b""


@pytest.fixture
def scripted(monkeypatch):
    from app.labs.docker_backend import DockerLabBackend

    def build(**scenario):
        fake = ScriptedDocker(**scenario)
        backend = object.__new__(DockerLabBackend)
        backend.settings = SimpleNamespace(labs_domain="labs.test")
        backend.docker = SimpleNamespace(containers=SimpleNamespace(get=lambda _name: fake))
        backend._psql = lambda sql, database="postgres": "\n".join(f"{m}:installed" for m in fake.installed)
        backend._wait_ready = lambda host, timeout=0: fake.calls.append("ready")
        return backend, fake

    return build


def test_a_good_apply_purges_caches_installs_then_restarts(scripted):
    backend, fake = scripted(side_process=(0, "2026-12-12 10:00:00,000 1 INFO lab odoo: ok\n"))
    outcome = backend.workspace_apply("lab_0123456789", ("academy_demo",), "19")
    assert outcome.ok is True
    assert fake.calls == ["lock-cleanup", "lock", "purge", "side-process", "restart", "ready", "unlock"]
    assert "-i academy_demo" in fake.side_command and "-u" not in fake.side_command
    assert "--stop-after-init" in fake.side_command and "--no-http" in fake.side_command


def test_an_installed_module_is_updated_not_installed_again(scripted):
    backend, fake = scripted(installed=("academy_demo",))
    backend.workspace_apply("lab_0123456789", ("academy_demo", "academy_autre"), "19")
    assert "-i academy_autre" in fake.side_command and "-u academy_demo" in fake.side_command


@pytest.mark.parametrize(
    "scenario",
    [
        (1, "2026-12-12 10:00:00,000 1 ERROR lab odoo.modules.loading: boom\n"),
        (0, "2026-12-12 10:00:00,000 1 CRITICAL lab odoo.modules.module: Couldn't load module academy_demo\n"),
    ],
)
def test_a_failed_apply_never_restarts_the_server(scripted, scenario):
    backend, fake = scripted(side_process=scenario)
    outcome = backend.workspace_apply("lab_0123456789", ("academy_demo",), "19")
    assert outcome.ok is False and outcome.output
    assert fake.restarted is False
    assert fake.calls[-1] == "unlock"  # le verrou est toujours libéré


def test_an_apply_that_times_out_is_reported_and_the_lock_released(scripted):
    backend, fake = scripted(side_process=(124, ""))
    outcome = backend.workspace_apply("lab_0123456789", ("academy_demo",), "19")
    assert outcome.ok is False and "trop de temps" in outcome.summary
    assert fake.restarted is False and fake.calls[-1] == "unlock"


def test_a_held_lock_refuses_the_apply_without_touching_anything(scripted):
    backend, fake = scripted(lock_free=False)
    with pytest.raises(WorkspaceBusy):
        backend.workspace_apply("lab_0123456789", ("academy_demo",), "19")
    assert "purge" not in fake.calls and "side-process" not in fake.calls
    assert "unlock" not in fake.calls  # le verrou d'une autre application n'est pas le nôtre : on ne le libère pas


def test_apply_refuses_unsafe_module_names(scripted):
    backend, fake = scripted()
    for bad in ("academy;rm", "../x", "Academy", ""):
        with pytest.raises(Exception):  # noqa: B017 (LabError)
            backend.workspace_apply("lab_0123456789", (bad,), "19")
    assert fake.calls == []
