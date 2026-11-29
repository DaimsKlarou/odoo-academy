"""Administration des comptes (règle 4 : rôles vérifiés côté serveur)."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.db import get_db
from app.deps import get_now, require_csrf, require_role
from app.models import Role, User
from app.schemas import RoleIn, UserOut

router = APIRouter(prefix="/admin", tags=["admin"])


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
