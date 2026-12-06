"""Centre de notifications : liste des dernières notifications, nombre de non lues, tout marquer comme lu."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, get_now, require_csrf
from app.models import Notification, User
from app.notifications import RETENTION
from app.schemas import NotificationOut, NotificationsOut

router = APIRouter(tags=["notifications"])


def _summary(db: Session, user: User, now: datetime, limit: int) -> NotificationsOut:
    since = now - RETENTION
    unread = (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == user.id, Notification.read_at.is_(None), Notification.created_at >= since)
        )
        or 0
    )
    rows = db.scalars(
        select(Notification)
        .where(Notification.user_id == user.id, Notification.created_at >= since)
        .order_by(Notification.id.desc())
        .limit(limit)
    ).all()
    items = [
        NotificationOut(
            id=n.id, kind=n.kind, payload=n.payload or {}, created_at=n.created_at, read=n.read_at is not None
        )
        for n in rows
    ]
    return NotificationsOut(unread=unread, items=items)


@router.get("/me/notifications", response_model=NotificationsOut)
def list_notifications(
    limit: int = Query(default=20, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> NotificationsOut:
    """Les dernières notifications de la personne connectée (30 jours) et le nombre de non lues."""
    return _summary(db, user, now, limit)


@router.post("/me/notifications/lues", response_model=NotificationsOut, dependencies=[Depends(require_csrf)])
def mark_all_read(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> NotificationsOut:
    """Marque comme lues toutes les notifications de la personne connectée (jamais celles d'une autre)."""
    db.execute(
        update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None)).values(read_at=now)
    )
    db.commit()
    return _summary(db, user, now, 20)
