"""Contrôles transverses : limitation de débit, rôles, en-têtes, erreurs, CORS, valeurs serveur."""

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models import AuditEvent, Role
from tests.conftest import ORIGIN, PASSWORD, login


def test_login_is_blocked_after_five_failures(client, make_user, clock):
    make_user()
    for _ in range(5):
        assert client.post("/auth/login", json={"email": "awa@academy-demo.ci", "password": "x"}).status_code == 401
    blocked = client.post("/auth/login", json={"email": "awa@academy-demo.ci", "password": PASSWORD})
    assert blocked.status_code == 429  # même avec le bon mot de passe (règle 6)
    assert blocked.headers["Retry-After"] == "900"

    clock.advance(minutes=16)
    assert client.post("/auth/login", json={"email": "awa@academy-demo.ci", "password": PASSWORD}).status_code == 200


def test_security_events_are_audited(client, make_user, db):
    make_user()
    client.post("/auth/login", json={"email": "awa@academy-demo.ci", "password": "x"})
    login(client)
    events = [e.event for e in db.scalars(select(AuditEvent).order_by(AuditEvent.id))]
    assert events == ["login_failure", "login_success"]


def test_admin_routes_are_forbidden_to_learners(client, make_user):
    make_user()
    csrf = login(client)
    assert client.get("/admin/users").status_code == 403
    other = make_user(email="b@academy-demo.ci")
    response = client.patch(f"/admin/users/{other.id}/role", json={"role": "admin"}, headers={"X-CSRF-Token": csrf})
    assert response.status_code == 403


def test_admin_can_change_a_role_and_it_is_audited(client, make_user, db):
    make_user(email="admin@academy-demo.ci", role=Role.ADMIN)
    learner = make_user(email="b@academy-demo.ci")
    csrf = login(client, "admin@academy-demo.ci")
    assert client.get("/admin/users").status_code == 200
    response = client.patch(f"/admin/users/{learner.id}/role", json={"role": "mentor"}, headers={"X-CSRF-Token": csrf})
    assert response.status_code == 200
    assert response.json()["role"] == "mentor"
    assert db.scalar(select(AuditEvent).where(AuditEvent.event == "role_change")) is not None


def test_security_headers_are_present(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["database"] == "ok"
    for header in (
        "X-Content-Type-Options",
        "X-Frame-Options",
        "Content-Security-Policy",
        "Strict-Transport-Security",
        "Referrer-Policy",
        "X-Request-ID",
    ):
        assert header in response.headers


def test_unhandled_errors_do_not_leak_details(app):
    @app.get("/boom")
    def boom():
        raise RuntimeError("SECRET_KEY=fuite dans /srv/app/config.py")

    response = TestClient(app, base_url="https://testserver", raise_server_exceptions=False).get("/boom")
    assert response.status_code == 500
    assert "SECRET_KEY" not in response.text
    assert "config.py" not in response.text
    assert response.json()["request_id"]


def test_cors_only_allows_the_configured_origin(client):
    allowed = client.options("/auth/login", headers={"Origin": ORIGIN, "Access-Control-Request-Method": "POST"})
    assert allowed.headers.get("access-control-allow-origin") == ORIGIN
    foreign = client.options(
        "/auth/login", headers={"Origin": "https://site-pirate.example", "Access-Control-Request-Method": "POST"}
    )
    assert "access-control-allow-origin" not in foreign.headers


def test_learner_cannot_set_xp_or_grade(client, make_user):
    make_user()
    csrf = login(client)
    response = client.patch("/me/preferences", json={"xp": 99999, "grade_level": 7}, headers={"X-CSRF-Token": csrf})
    assert response.status_code == 422
    assert client.get("/me/progression").json()["xp"] == 0


def test_state_changes_require_csrf(client, make_user):
    make_user()
    login(client)
    assert client.patch("/me/preferences", json={"daily_goal_minutes": 45}).status_code == 403
    assert client.post("/activity/heartbeat", json={"source": "lecon"}).status_code == 403


def test_docs_are_disabled_in_production(settings, app):
    from app.main import create_app

    prod = settings.model_copy(update={"env": "prod"})
    client = TestClient(create_app(prod, engine=app.state.engine), base_url="https://testserver")
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404
