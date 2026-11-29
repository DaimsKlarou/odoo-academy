"""Journal d'audit et limitation des tentatives (règles 6 et 26).

Les compteurs s'appuient sur la table `audit_events` : ils fonctionnent avec plusieurs workers sans Redis.
"""

import logging
import uuid
from datetime import datetime, timedelta

from fastapi import Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import AuditEvent

logger = logging.getLogger("academy.audit")


def client_ip(request: Request) -> str | None:
    # Derrière le reverse proxy, uvicorn doit être lancé avec --proxy-headers et --forwarded-allow-ips.
    return request.client.host if request.client else None


def record(
    db: Session,
    event: str,
    now: datetime,
    *,
    user_id: uuid.UUID | None = None,
    subject: str | None = None,
    ip: str | None = None,
    detail: str | None = None,
) -> None:
    db.add(AuditEvent(at=now, event=event, user_id=user_id, subject=subject, ip=ip, detail=detail))
    logger.info("audit event=%s user=%s ip=%s", event, user_id, ip)


def count_recent(
    db: Session,
    event: str,
    now: datetime,
    window: timedelta,
    *,
    subject: str | None = None,
    ip: str | None = None,
) -> int:
    conditions = []
    if subject:
        conditions.append(AuditEvent.subject == subject)
    if ip:
        conditions.append(AuditEvent.ip == ip)
    if not conditions:
        return 0
    query = select(func.count()).where(
        AuditEvent.event == event,
        AuditEvent.at >= now - window,
        or_(*conditions),
    )
    return db.scalar(query) or 0
