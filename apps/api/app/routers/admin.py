"""Administration des comptes (règle 4 : rôles vérifiés côté serveur)."""

import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import audit
from app.db import get_db
from app.deps import get_now, require_csrf, require_role
from app.domain.grades import grade_for_level
from app.models import Certificate, InterviewAttempt, LabSession, Role, User
from app.schemas import RoleIn, UserOut

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/labs/capacity")
def labs_capacity(
    request: Request,
    _admin: User = Depends(require_role(Role.ADMIN, Role.FORMATEUR)),
    db: Session = Depends(get_db),
) -> dict:
    """Capacité des labs : places, file d'attente, veille, mémoire demandée et mémoire de la machine Docker."""
    from app.labs import service  # import local : le module des labs charge Docker

    return service.capacity_report(db, request.app.state.settings, request.app.state.lab_backend())


@router.get("/users", response_model=list[UserOut])
def list_users(
    _admin: User = Depends(require_role(Role.ADMIN, Role.FORMATEUR)),
    db: Session = Depends(get_db),
) -> list[User]:
    return list(db.scalars(select(User).order_by(User.created_at).limit(500)))


@router.patch("/users/{user_id}/role", response_model=UserOut, dependencies=[Depends(require_csrf)])
def change_role(
    user_id: uuid.UUID,
    body: RoleIn,
    request: Request,
    admin: User = Depends(require_role(Role.ADMIN)),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> User:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Utilisateur introuvable")
    if target.id == admin.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Impossible de modifier son propre rôle")
    previous, target.role = target.role, body.role
    audit.record(
        db,
        "role_change",
        now,
        user_id=target.id,
        ip=audit.client_ip(request),
        detail=f"{previous} -> {body.role} par {admin.id}",
    )
    db.commit()
    return target


@router.get("/suivi")
def learners_tracking(
    _staff: User = Depends(require_role(Role.ADMIN, Role.FORMATEUR, Role.MENTOR)),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    """Suivi des apprenants : grade, XP, série, dernière activité, labs résolus, entretiens."""
    labs_done = dict(
        db.execute(
            select(LabSession.user_id, func.count(func.distinct(LabSession.lab_id)))
            .where(LabSession.completed_at.is_not(None))
            .group_by(LabSession.user_id)
        ).all()
    )
    interviews = dict(
        db.execute(select(InterviewAttempt.user_id, func.count()).group_by(InterviewAttempt.user_id)).all()
    )
    learners = list(db.scalars(select(User).where(User.role == Role.APPRENANT).order_by(User.xp.desc()).limit(500)))
    week_ago = now - timedelta(days=7)
    return {
        "totaux": {
            "apprenants": len(learners),
            "actifs_7_jours": sum(1 for u in learners if u.last_heartbeat_at and u.last_heartbeat_at >= week_ago),
            "certificats": db.scalar(select(func.count()).select_from(Certificate)) or 0,
            "labs_en_cours": db.scalar(
                select(func.count()).select_from(LabSession).where(LabSession.status == "running")
            )
            or 0,
        },
        "apprenants": [
            {
                "id": u.id,
                "nom": u.display_name,
                "email": u.email,
                "grade": grade_for_level(u.grade_level).title,
                "xp": u.xp,
                "serie": u.streak_current,
                "derniere_activite": u.last_heartbeat_at,
                "labs_resolus": labs_done.get(u.id, 0),
                "entretiens": interviews.get(u.id, 0),
                "actif": u.is_active,
            }
            for u in learners
        ],
    }
