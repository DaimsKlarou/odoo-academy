"""Rappels quotidiens (docs/produit/notifications-progression.md) : un e-mail par jour, à l'heure choisie dans
les réglages, seulement si l'objectif du jour n'est pas encore atteint. Lancé toutes les 5 minutes par l'API."""

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.config import Settings
from app.mailer import send_mail
from app.models import AuditEvent, DailyActivity, User

logger = logging.getLogger("academy.rappels")
EVENT = "daily_reminder"


def send_daily_reminders(db: Session, settings: Settings, now: datetime) -> int:
    """Envoie les rappels dus à cette heure ; renvoie leur nombre. Sûr à relancer : un rappel par jour au plus."""
    sent = 0
    users = list(db.scalars(select(User).where(User.is_active.is_(True), User.reminder_hour.is_not(None))))
    for user in users:
        local_now = now.astimezone(ZoneInfo(user.timezone))
        if local_now.hour != user.reminder_hour:
            continue
        day = local_now.date()
        subject = f"{user.id}:{day.isoformat()}"
        if db.scalar(select(AuditEvent.id).where(AuditEvent.event == EVENT, AuditEvent.subject == subject)):
            continue  # déjà envoyé aujourd'hui
        row = db.get(DailyActivity, (user.id, day))
        if row is not None and row.goal_met:
            continue  # objectif atteint : pas de rappel
        done = (row.active_seconds // 60) if row else 0
        text = (
            f"Bonjour {user.display_name},\n\n"
            f"Votre objectif du jour : {user.daily_goal_minutes} minutes de formation. "
            f"Vous en êtes à {done} minute{'s' if done > 1 else ''}.\n"
            f"Une leçon de 12 minutes suffit pour avancer : {settings.public_url}/academie\n\n"
            f"Série en cours : {user.streak_current} jour{'s' if user.streak_current > 1 else ''}. "
            "Modifier l'heure du rappel ou le désactiver : Réglages."
        )
        try:
            send_mail(settings, user.email, "Kairos Académie : votre objectif du jour", text)
        except Exception:
            logger.exception("Rappel non envoyé à l'utilisateur %s", user.id)
            continue
        audit.record(db, EVENT, now, user_id=user.id, subject=subject)
        db.commit()
        sent += 1
    return sent
