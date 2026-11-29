"""Inscription, connexion, rafraîchissement et déconnexion (règles 1, 2, 5, 6, 15, 16 et 26).

Session par cookies :
- `access`  : JWT de 15 min, HttpOnly ;
- `refresh` : jeton opaque de 30 jours, HttpOnly, haché en base, à usage unique (rotation) ;
- `csrf`    : jeton aléatoire, HttpOnly ; le front reçoit sa valeur dans le corps de la réponse et la renvoie
              dans l'en-tête X-CSRF-Token.
"""

import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import audit
from app.config import Settings
from app.db import get_db
from app.deps import (
    ACCESS_COOKIE,
    CSRF_COOKIE,
    REFRESH_COOKIE,
    cookie_name,
    get_now,
    get_settings,
    require_csrf,
)
from app.models import RefreshToken, User
from app.schemas import CsrfOut, LoginIn, RegisterIn, SessionOut, UserOut
from app.security import (
    create_access_token,
    hash_password,
    new_opaque_token,
    password_needs_rehash,
    read_access_token,
    sha256_hex,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])

REGISTER_MESSAGE = "Demande d'inscription reçue. Vous pouvez vous connecter si le compte a été créé."
INVALID_CREDENTIALS = "Identifiants invalides"


def _set_cookie(response: Response, settings: Settings, base: str, value: str, max_age: int) -> None:
    response.set_cookie(
        cookie_name(settings, base),
        value,
        max_age=max_age,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )


def _clear_cookies(response: Response, settings: Settings) -> None:
    for base in (ACCESS_COOKIE, REFRESH_COOKIE, CSRF_COOKIE):
        response.delete_cookie(
            cookie_name(settings, base), path="/", secure=settings.cookie_secure, httponly=True, samesite="lax"
        )


def _open_session(
    db: Session,
    response: Response,
    settings: Settings,
    user: User,
    now: datetime,
    family_id: uuid.UUID | None = None,
) -> str:
    """Émet les trois cookies de session et renvoie le jeton CSRF à transmettre au front."""
    refresh_value = new_opaque_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            family_id=family_id or uuid.uuid4(),
            token_hash=sha256_hex(refresh_value),
            created_at=now,
            expires_at=now + timedelta(days=settings.refresh_token_days),
        )
    )
    csrf_value = new_opaque_token()
    access_max_age = settings.access_token_minutes * 60
    refresh_max_age = settings.refresh_token_days * 86_400
    access = create_access_token(user.id, settings.secret_key, now, settings.access_token_minutes)
    _set_cookie(response, settings, ACCESS_COOKIE, access, access_max_age)
    _set_cookie(response, settings, REFRESH_COOKIE, refresh_value, refresh_max_age)
    _set_cookie(response, settings, CSRF_COOKIE, csrf_value, refresh_max_age)
    return csrf_value


@router.post("/register", status_code=status.HTTP_202_ACCEPTED)
def register(
    body: RegisterIn,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> dict[str, str]:
    ip = audit.client_ip(request)
    if audit.count_recent(db, "register", now, timedelta(hours=1), ip=ip) >= settings.register_max_per_hour:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Trop de tentatives, réessayez plus tard")

    email = body.email.lower()
    # Réponse identique que l'adresse soit libre ou non : on ne révèle pas quels comptes existent.
    if db.scalar(select(User.id).where(User.email == email)) is None:
        user = User(
            email=email,
            password_hash=hash_password(body.password),
            display_name=body.display_name,
            created_at=now,
        )
        db.add(user)
        db.flush()
        audit.record(db, "register", now, user_id=user.id, ip=ip)
    else:
        audit.record(db, "register", now, subject=sha256_hex(email), ip=ip, detail="adresse déjà utilisée")
    db.commit()
    return {"detail": REGISTER_MESSAGE}


@router.post("/login", response_model=SessionOut)
def login(
    body: LoginIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> SessionOut:
    email = body.email.lower()
    subject, ip = sha256_hex(email), audit.client_ip(request)
    window = timedelta(minutes=settings.login_window_minutes)

    failures = audit.count_recent(db, "login_failure", now, window, subject=subject)
    ip_failures = audit.count_recent(db, "login_failure", now, window, ip=ip)
    if failures >= settings.login_max_failures or ip_failures >= settings.login_max_failures * 4:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Trop de tentatives de connexion, réessayez plus tard",
            headers={"Retry-After": str(int(window.total_seconds()))},
        )

    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(user.password_hash, body.password) or not user.is_active:
        if user is None:
            verify_password(None, body.password)  # même coût de calcul que pour un compte existant
        audit.record(db, "login_failure", now, user_id=user.id if user else None, subject=subject, ip=ip)
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, INVALID_CREDENTIALS)

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
    csrf_token = _open_session(db, response, settings, user, now)
    audit.record(db, "login_success", now, user_id=user.id, ip=ip)
    db.commit()
    return SessionOut(user=UserOut.model_validate(user), csrf_token=csrf_token)


@router.post("/refresh", response_model=SessionOut, dependencies=[Depends(require_csrf)])
def refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> SessionOut | JSONResponse:
    def reject() -> JSONResponse:
        # Réponse construite ici (et non une exception) pour que l'effacement des cookies soit bien envoyé.
        rejected = JSONResponse({"detail": "Session expirée"}, status_code=status.HTTP_401_UNAUTHORIZED)
        _clear_cookies(rejected, settings)
        return rejected

    value = request.cookies.get(cookie_name(settings, REFRESH_COOKIE))
    if not value:
        return reject()
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == sha256_hex(value)))
    if token is None:
        return reject()

    if token.revoked_at is not None:
        # Jeton déjà utilisé : il a probablement été volé. Toute la famille de session est révoquée.
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == token.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        audit.record(db, "refresh_reuse", now, user_id=token.user_id, ip=audit.client_ip(request))
        db.commit()
        return reject()

    user = db.get(User, token.user_id)
    if token.expires_at <= now or user is None or not user.is_active:
        return reject()

    token.revoked_at = now
    csrf_token = _open_session(db, response, settings, user, now, family_id=token.family_id)
    db.commit()
    return SessionOut(user=UserOut.model_validate(user), csrf_token=csrf_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)])
def logout(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> Response:
    value = request.cookies.get(cookie_name(settings, REFRESH_COOKIE))
    if value:
        token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == sha256_hex(value)))
        if token is not None and token.revoked_at is None:
            token.revoked_at = now
            audit.record(db, "logout", now, user_id=token.user_id, ip=audit.client_ip(request))
            db.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_cookies(response, settings)
    return response


@router.get("/csrf", response_model=CsrfOut)
def csrf(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> CsrfOut:
    """Redonne le jeton CSRF au front après un rechargement de page.

    Accepté avec un jeton d'accès valide ou une session de rafraîchissement valide : sans cela, une page
    rechargée après l'expiration du jeton d'accès ne pourrait plus rafraîchir la session (le rafraîchissement
    exige le jeton CSRF). La réponse n'est lisible que par les origines autorisées par CORS (règle 17).
    """
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expirée")
    value = request.cookies.get(cookie_name(settings, CSRF_COOKIE))
    if not value:
        raise unauthorized
    access = request.cookies.get(cookie_name(settings, ACCESS_COOKIE))
    if access and read_access_token(access, settings.secret_key, now):
        return CsrfOut(csrf_token=value)
    refresh_value = request.cookies.get(cookie_name(settings, REFRESH_COOKIE))
    token = (
        db.scalar(select(RefreshToken).where(RefreshToken.token_hash == sha256_hex(refresh_value)))
        if refresh_value
        else None
    )
    if token is None or token.revoked_at is not None or token.expires_at <= now:
        raise unauthorized
    return CsrfOut(csrf_token=value)
