"""Rappels quotidiens (docs/produit/notifications-progression.md) : un e-mail par jour, à l'heure choisie dans
les réglages, seulement si l'objectif du jour n'est pas encore atteint. Lancé toutes les 5 minutes par l'API."""

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.config import Settings
from app.mailer import send_mail
from app.models import AuditEvent, Conversation, ConversationMember, DailyActivity, Note, NoteTask, User
from app.notifications import notify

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


def send_task_reminders(db: Session, settings: Settings, now: datetime) -> int:
    """Rappels d'échéance des tâches du bloc-notes : une notification (la cloche) et un e-mail par tâche, une fois.

    Une tâche cochée, sans rappel ou dont l'échéance était déjà passée quand elle a été écrite n'est pas rappelée
    (`notified_at` est alors posé à l'enregistrement). Sûr à relancer : `notified_at` marque le rappel envoyé.
    """
    due = list(
        db.scalars(
            select(NoteTask)
            .where(
                NoteTask.done.is_(False),
                NoteTask.remind.is_(True),
                NoteTask.notified_at.is_(None),
                NoteTask.due_at.is_not(None),
                NoteTask.due_at <= now,
            )
            .limit(500)
        )
    )
    sent = 0
    for task in due:
        note, user = db.get(Note, task.note_id), db.get(User, task.user_id)
        task.notified_at = now
        if note is None or user is None or not user.is_active:
            db.commit()
            continue
        title = f"{note.icon} {note.title}" if note.icon else note.title
        notify(db, user.id, "tache", {"note_id": str(note.id), "texte": task.text[:140], "page": title[:120]}, now)
        db.commit()
        sent += 1
        text = (
            f"Bonjour {user.display_name},\n\n"
            f"Rappel de tâche : {task.text}\n"
            f"Page : {title}\n\n"
            f"Ouvrir la page : {settings.public_url}/notes?page={note.id}\n"
            "Cochez la tâche dans la page ou dans « Mes tâches » pour ne plus la voir."
        )
        try:
            send_mail(settings, user.email, "Kairos Académie : rappel de tâche", text)
        except Exception:
            logger.exception("Rappel de tâche non envoyé par e-mail à l'utilisateur %s", user.id)
    return sent


MESSAGE_EMAIL_DELAY = timedelta(minutes=15)
MESSAGE_EMAIL_GAP = timedelta(days=1)


def send_message_emails(db: Session, settings: Settings, now: datetime) -> int:
    """E-mail « vous avez un message » pour un message privé resté non lu 15 minutes.

    Au plus un par conversation et par jour, seulement si la personne l'accepte (Réglages). Le contenu du message
    n'est jamais recopié dans l'e-mail : seulement le pseudo de l'expéditeur et un lien vers la messagerie.
    """
    rows = db.execute(
        select(ConversationMember, User)
        .join(User, User.id == ConversationMember.user_id)
        .join(Conversation, Conversation.id == ConversationMember.conversation_id)
        .where(
            Conversation.kind == "prive",
            ConversationMember.unread_since.is_not(None),
            ConversationMember.unread_since <= now - MESSAGE_EMAIL_DELAY,
            (ConversationMember.emailed_at.is_(None)) | (ConversationMember.emailed_at <= now - MESSAGE_EMAIL_GAP),
            User.is_active.is_(True),
            User.message_email.is_(True),
        )
        .limit(500)
    ).all()
    sent = 0
    for member, user in rows:
        sender = db.scalar(
            select(User)
            .join(ConversationMember, ConversationMember.user_id == User.id)
            .where(ConversationMember.conversation_id == member.conversation_id, User.id != user.id)
        )
        member.emailed_at = now
        db.commit()
        who = sender.pseudo if sender and sender.pseudo else "Un membre"
        text = (
            f"Bonjour {user.display_name},\n\n"
            f"{who} vous a écrit sur Kairos Académie.\n\n"
            f"Lire et répondre : {settings.public_url}/messagerie?c={member.conversation_id}\n\n"
            "Pour ne plus recevoir ces e-mails : Réglages, section Communauté."
        )
        try:
            send_mail(settings, user.email, f"Kairos Académie : nouveau message de {who}", text)
            sent += 1
        except Exception:
            logger.exception("E-mail de message non lu non envoyé à l'utilisateur %s", user.id)
    return sent
