"""Dépendances FastAPI communes : configuration, horloge, utilisateur courant, CSRF, rôles."""

from collections.abc import Callable
from datetime import UTC, datetime

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import get_db
from app.models import Role, User
from app.security import read_access_token, tokens_match

ACCESS_COOKIE = "access"
REFRESH_COOKIE = "refresh"
CSRF_COOKIE = "csrf"
CSRF_HEADER = "X-CSRF-Token"


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_now() -> datetime:
    """Horloge de l'application (remplacée dans les tests pour simuler le passage du temps)."""
    return datetime.now(UTC)


def cookie_name(settings: Settings, base: str) -> str:
    return f"{settings.cookie_prefix}{base}"


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> User:
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentification requise")
    token = request.cookies.get(cookie_name(settings, ACCESS_COOKIE))
    if not token:
        raise unauthorized
    user_id = read_access_token(token, settings.secret_key, now)
    if user_id is None:
        raise unauthorized
    # L'utilisateur est relu à chaque requête : un compte désactivé ou un rôle retiré s'applique immédiatement.
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized
    return user


def require_csrf(request: Request, settings: Settings = Depends(get_settings)) -> None:
    """Double soumission : l'en-tête X-CSRF-Token doit égaler le cookie CSRF (règle 16)."""
    expected = request.cookies.get(cookie_name(settings, CSRF_COOKIE))
    if not tokens_match(expected, request.headers.get(CSRF_HEADER)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Jeton CSRF manquant ou invalide")


def require_role(*roles: Role) -> Callable[..., User]:
    allowed = {str(role) for role in roles}

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Accès refusé")
        return user

    return checker
