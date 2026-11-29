import os
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url
from sqlalchemy.pool import StaticPool

from app.config import Settings
from app.db import make_engine
from app.deps import get_now
from app.main import create_app
from app.models import Base, Role, User
from app.security import hash_password

PASSWORD = "mot-de-passe-solide-2026"
ORIGIN = "https://app.academy.test"


class Clock:
    """Horloge contrôlable : permet de simuler le passage du temps (expiration, jours, séries)."""

    def __init__(self) -> None:
        # 10 h à Abidjan (UTC+0), un lundi.
        self.now = datetime(2026, 11, 30, 10, 0, tzinfo=UTC)

    def advance(self, **kwargs) -> None:
        self.now += timedelta(**kwargs)

    def __call__(self) -> datetime:
        return self.now


# Par défaut, SQLite en mémoire. Pour tester sur PostgreSQL :
#   ACADEMY_TEST_DATABASE_URL=postgresql+psycopg://... uv run pytest
# ATTENTION : les tables de cette base sont supprimées et recréées à chaque test.
TEST_DATABASE_URL = os.environ.get("ACADEMY_TEST_DATABASE_URL")
if TEST_DATABASE_URL and not make_url(TEST_DATABASE_URL).database.endswith(("_test", "_dev")):
    raise RuntimeError("ACADEMY_TEST_DATABASE_URL doit viser une base *_test ou *_dev (tables effacées)")


@pytest.fixture
def settings(monkeypatch) -> Settings:
    # Les tests ne dépendent d'aucune variable ACADEMY_* de l'environnement de la machine.
    for name in list(os.environ):
        if name.startswith("ACADEMY_"):
            monkeypatch.delenv(name)
    return Settings(
        _env_file=None,  # les tests ignorent le .env local
        env="test",
        secret_key="cle-de-test-suffisamment-longue-pour-hs256-0123456789",
        database_url="sqlite://",
        allowed_origins=[ORIGIN],
        cookie_secure=True,
    )


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def app(settings, clock):
    if TEST_DATABASE_URL:
        engine = make_engine(TEST_DATABASE_URL)
        Base.metadata.drop_all(engine)
    else:
        engine = make_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    application = create_app(settings, engine=engine)
    application.dependency_overrides[get_now] = clock
    yield application
    if TEST_DATABASE_URL:
        Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(app) -> TestClient:
    # HTTPS : les cookies Secure / __Host- ne sont renvoyés que sur une connexion chiffrée.
    return TestClient(app, base_url="https://testserver")


@pytest.fixture
def db(app):
    session = app.state.sessionmaker()
    yield session
    session.close()


@pytest.fixture
def make_user(db, clock):
    def _make(email: str = "awa@academy-demo.ci", role: Role = Role.APPRENANT, **fields) -> User:
        user = User(
            email=email,
            password_hash=hash_password(PASSWORD),
            display_name="Awa",
            role=role,
            created_at=clock.now,
            **fields,
        )
        db.add(user)
        db.commit()
        return user

    return _make


def login(client: TestClient, email: str = "awa@academy-demo.ci", password: str = PASSWORD) -> str:
    """Connecte le client et renvoie le jeton CSRF."""
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["csrf_token"]
