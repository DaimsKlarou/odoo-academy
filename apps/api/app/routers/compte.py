"""Compte : changement de mot de passe et réinitialisation par e-mail (lien à usage unique, 30 minutes)."""

from datetime import datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app import audit
from app.config import Settings
from app.db import get_db
from app.deps import get_current_user, get_now, get_settings, require_csrf
from app.mailer import send_mail
from app.models import LabSession, LessonProgress, PasswordReset, PlacementAttempt, RefreshToken, User
from app.security import hash_password, new_opaque_token, sha256_hex, verify_password

router = APIRouter(tags=["compte"])
RESET_MINUTES = 30
RESET_MAX_PER_HOUR = 3
FORGOT_MESSAGE = "Si un compte existe pour cette adresse, un e-mail de réinitialisation vient d'être envoyé."


class PasswordChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=12, max_length=128)


def _revoke_sessions(db: Session, user: User, now: datetime) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )


@router.post("/me/mot-de-passe", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)])
def change_password(
    body: PasswordChangeIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> None:
    if not verify_password(user.password_hash, body.current_password):
        audit.record(db, "password_change_failure", now, user_id=user.id, ip=audit.client_ip(request))
        db.commit()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mot de passe actuel incorrect")
    user.password_hash = hash_password(body.new_password)
    _revoke_sessions(db, user, now)  # les autres appareils devront se reconnecter
    audit.record(db, "password_change", now, user_id=user.id, ip=audit.client_ip(request))
    db.commit()


@router.post("/auth/mot-de-passe-oublie", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(
    body: ForgotIn,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> dict[str, str]:
    email, ip = body.email.lower(), audit.client_ip(request)
    subject = sha256_hex(email)
    window = timedelta(hours=1)
    if audit.count_recent(db, "password_reset_request", now, window, subject=subject) >= RESET_MAX_PER_HOUR or (
        audit.count_recent(db, "password_reset_request", now, window, ip=ip) >= RESET_MAX_PER_HOUR * 5
    ):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Trop de demandes, réessayez plus tard")
    audit.record(db, "password_reset_request", now, subject=subject, ip=ip)
    user = db.scalar(select(User).where(User.email == email, User.is_active.is_(True)))
    if user is not None:
        token = new_opaque_token()
        db.add(
            PasswordReset(
                user_id=user.id,
                token_hash=sha256_hex(token),
                created_at=now,
                expires_at=now + timedelta(minutes=RESET_MINUTES),
            )
        )
        link = f"{settings.public_url}/reinitialiser?jeton={token}"
        text = (
            f"Bonjour {user.display_name},\n\n"
            f"Pour choisir un nouveau mot de passe, ouvrez ce lien (valable {RESET_MINUTES} minutes) :\n{link}\n\n"
            "Si vous n'êtes pas à l'origine de cette demande, ignorez cet e-mail."
        )
        background.add_task(send_mail, settings, user.email, "Kairos Académie : réinitialiser le mot de passe", text)
    db.commit()
    # Réponse identique que le compte existe ou non (règle : ne pas révéler les comptes).
    return {"detail": FORGOT_MESSAGE}


@router.post("/auth/reinitialiser", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(
    body: ResetIn,
    request: Request,
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> None:
    reset = db.scalar(select(PasswordReset).where(PasswordReset.token_hash == sha256_hex(body.token)))
    if reset is None or reset.used_at is not None or reset.expires_at < now:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Lien invalide ou expiré : refaites une demande.")
    user = db.get(User, reset.user_id)
    reset.used_at = now
    user.password_hash = hash_password(body.new_password)
    _revoke_sessions(db, user, now)
    audit.record(db, "password_reset", now, user_id=user.id, ip=audit.client_ip(request))
    db.commit()


class ResetProgressIn(BaseModel):
    password: str = Field(min_length=1, max_length=128)


@router.post("/me/reinitialiser-progression", dependencies=[Depends(require_csrf)])
def reset_progress(
    body: ResetProgressIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    """Recommencer la formation : leçons, tests de niveau, XP et série remis à zéro (mot de passe exigé).

    Les grades, certificats et médailles déjà obtenus restent acquis : ce sont des attestations délivrées.
    """
    if not verify_password(user.password_hash, body.password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mot de passe incorrect")
    db.execute(delete(LessonProgress).where(LessonProgress.user_id == user.id))
    db.execute(delete(PlacementAttempt).where(PlacementAttempt.user_id == user.id))
    # L'XP des labs pourra être regagnée une fois en refaisant les tickets.
    db.execute(update(LabSession).where(LabSession.user_id == user.id).values(xp_awarded=0))
    user.xp = 0
    user.streak_current = 0
    user.last_goal_day = None
    audit.record(db, "progress_reset", now, user_id=user.id, ip=audit.client_ip(request))
    db.commit()
    return {"xp": 0}
