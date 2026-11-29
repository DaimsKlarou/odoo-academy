"""Parcours d'authentification (règles 1, 2, 5, 15 et 16 du référentiel sécurité)."""

from sqlalchemy import select

from app.models import RefreshToken, User
from tests.conftest import PASSWORD, login


def test_register_then_login_and_read_profile(client, db):
    response = client.post(
        "/auth/register",
        json={"email": "Kofi@Academy-Demo.ci", "password": PASSWORD, "display_name": "Kofi"},
    )
    assert response.status_code == 202

    user = db.scalar(select(User).where(User.email == "kofi@academy-demo.ci"))
    assert user is not None
    assert user.password_hash.startswith("$argon2id$")  # règle 2
    assert PASSWORD not in user.password_hash

    login(client, "kofi@academy-demo.ci")
    me = client.get("/me")
    assert me.status_code == 200
    assert me.json()["email"] == "kofi@academy-demo.ci"
    assert me.json()["role"] == "apprenant"


def test_register_does_not_reveal_existing_accounts(client, make_user):
    make_user()
    body = {"email": "awa@academy-demo.ci", "password": PASSWORD, "display_name": "Autre"}
    first = client.post("/auth/register", json=body)
    body["email"] = "nouvelle@academy-demo.ci"
    second = client.post("/auth/register", json=body)
    assert first.status_code == second.status_code == 202
    assert first.json() == second.json()


def test_register_rejects_weak_password_and_unknown_fields(client):
    weak = client.post("/auth/register", json={"email": "a@b-demo.ci", "password": "court", "display_name": "Aa"})
    assert weak.status_code == 422
    extra = client.post(
        "/auth/register",
        json={"email": "a@b-demo.ci", "password": PASSWORD, "display_name": "Aa", "role": "admin"},
    )
    assert extra.status_code == 422  # impossible de s'attribuer un rôle à l'inscription


def test_session_cookies_are_hardened(client, make_user):
    make_user()
    response = client.post("/auth/login", json={"email": "awa@academy-demo.ci", "password": PASSWORD})
    cookies = response.headers.get_list("set-cookie")
    assert len(cookies) == 3
    for cookie in cookies:
        assert cookie.startswith("__Host-")
        lowered = cookie.lower()
        assert "httponly" in lowered
        assert "secure" in lowered
        assert "samesite=lax" in lowered
        assert "path=/" in lowered


def test_protected_routes_require_a_session(client):
    assert client.get("/me").status_code == 401
    assert client.get("/me/progression").status_code == 401


def test_wrong_password_and_unknown_email_get_same_answer(client, make_user):
    make_user()
    wrong = client.post("/auth/login", json={"email": "awa@academy-demo.ci", "password": "mauvais"})
    unknown = client.post("/auth/login", json={"email": "inconnu@academy-demo.ci", "password": "mauvais"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_access_token_expires_after_15_minutes(client, make_user, clock):
    make_user()
    login(client)
    clock.advance(minutes=14)
    assert client.get("/me").status_code == 200
    clock.advance(minutes=2)
    assert client.get("/me").status_code == 401


def test_refresh_rotates_tokens_and_restores_access(client, make_user, clock):
    make_user()
    csrf = login(client)
    clock.advance(minutes=20)
    assert client.get("/me").status_code == 401

    response = client.post("/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert response.status_code == 200
    assert response.json()["csrf_token"] != csrf
    assert client.get("/me").status_code == 200


def test_refresh_token_reuse_revokes_the_whole_session(client, make_user, db):
    make_user()
    csrf = login(client)
    stolen_refresh = client.cookies.get("__Host-refresh")
    stolen_csrf = client.cookies.get("__Host-csrf")

    # L'utilisateur légitime rafraîchit sa session : l'ancien jeton est consommé.
    new_csrf = client.post("/auth/refresh", headers={"X-CSRF-Token": csrf}).json()["csrf_token"]

    # Un attaquant rejoue l'ancien jeton.
    attacker_cookies = {"__Host-refresh": stolen_refresh, "__Host-csrf": stolen_csrf}
    replay = client.post("/auth/refresh", headers={"X-CSRF-Token": stolen_csrf}, cookies=attacker_cookies)
    assert replay.status_code == 401

    # Tous les jetons de la famille sont révoqués, y compris celui de l'utilisateur légitime.
    assert db.scalar(select(RefreshToken).where(RefreshToken.revoked_at.is_(None))) is None
    client.cookies.clear()
    client.cookies.set("__Host-refresh", "inutile")
    assert client.post("/auth/refresh", headers={"X-CSRF-Token": new_csrf}).status_code in (401, 403)


def test_refresh_requires_csrf_token(client, make_user):
    make_user()
    login(client)
    assert client.post("/auth/refresh").status_code == 403
    assert client.post("/auth/refresh", headers={"X-CSRF-Token": "faux"}).status_code == 403


def test_logout_revokes_session(client, make_user, db):
    make_user()
    csrf = login(client)
    response = client.post("/auth/logout", headers={"X-CSRF-Token": csrf})
    assert response.status_code == 204
    assert all("max-age=0" in c.lower() for c in response.headers.get_list("set-cookie"))
    assert db.scalar(select(RefreshToken).where(RefreshToken.revoked_at.is_(None))) is None
    assert client.get("/me").status_code == 401


def test_csrf_token_can_be_recovered_after_reload(client, make_user):
    make_user()
    csrf = login(client)
    assert client.get("/auth/csrf").json()["csrf_token"] == csrf


def test_disabled_account_loses_access_immediately(client, make_user, db):
    user = make_user()
    login(client)
    user.is_active = False
    db.commit()
    assert client.get("/me").status_code == 401


def test_csrf_recovery_works_after_access_token_expiry(client, make_user, clock):
    """Page rechargée après 20 min : le front récupère le jeton CSRF puis rafraîchit la session."""
    make_user()
    csrf = login(client)
    clock.advance(minutes=20)
    assert client.get("/me").status_code == 401
    recovered = client.get("/auth/csrf")
    assert recovered.status_code == 200
    assert recovered.json()["csrf_token"] == csrf
    assert client.post("/auth/refresh", headers={"X-CSRF-Token": csrf}).status_code == 200
    assert client.get("/me").status_code == 200


def test_csrf_recovery_is_refused_after_logout(client, make_user):
    make_user()
    csrf = login(client)
    refresh_cookie, csrf_cookie = client.cookies.get("__Host-refresh"), client.cookies.get("__Host-csrf")
    client.post("/auth/logout", headers={"X-CSRF-Token": csrf})
    client.cookies.set("__Host-refresh", refresh_cookie)
    client.cookies.set("__Host-csrf", csrf_cookie)
    assert client.get("/auth/csrf").status_code == 401
