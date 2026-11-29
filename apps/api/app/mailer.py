"""Envoi d'e-mails (SMTP avec STARTTLS). Sans serveur SMTP configuré, l'e-mail est écrit dans le journal."""

import logging
import smtplib
from email.message import EmailMessage

from app.config import Settings

logger = logging.getLogger("academy.mail")


def send_mail(settings: Settings, to: str, subject: str, text: str) -> None:
    message = EmailMessage()
    message["From"] = settings.mail_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)
    if not settings.smtp_host:
        # Développement : rien ne part, le contenu (lien compris) est lisible dans le journal de l'API.
        logger.info("E-mail non envoyé (SMTP non configuré) à=%s sujet=%s\n%s", to, subject, text)
        return
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password or "")
        smtp.send_message(message)
