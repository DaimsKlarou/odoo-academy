"""Mode Aventure : la montagne (villes et défis) et les indices payants.

Les défis eux-mêmes sont des labs (démarrage, vérification et score : app/routers/labs.py, app/labs/service.py).
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import aventure as adventure
from app.db import get_db
from app.deps import get_current_user, require_csrf
from app.labs.catalog import LabDefinition
from app.models import AdventureProgress, User
from app.routers.labs import user_version

router = APIRouter(prefix="/aventure", tags=["aventure"])


def _defis(request: Request, version: str) -> list[LabDefinition]:
    catalog = request.app.state.lab_catalog
    return sorted(
        (lab for lab in catalog.values() if lab.kind == "aventure" and version in lab.versions), key=lambda d: d.id
    )


def _rows(db: Session, user: User, version: str) -> dict[str, AdventureProgress]:
    rows = db.scalars(
        select(AdventureProgress).where(AdventureProgress.user_id == user.id, AdventureProgress.odoo_version == version)
    )
    return {row.code: row for row in rows}


@router.get("")
def overview(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    version = user_version(db, user)
    towns = request.app.state.towns
    rows = _rows(db, user, version)
    points = sum(r.best_score for r in rows.values())
    defis = _defis(request, version)
    return {
        "points": points,
        "odoo_version": version,
        "villes": [
            {
                "id": t.id,
                "nom": t.nom,
                "altitude": t.altitude,
                "ambiance": t.ambiance,
                "seuil": t.seuil,
                "debloquee": points >= t.seuil,
                "defis": [
                    {
                        "code": d.id,
                        "titre": d.titre,
                        "niveau": d.niveau,
                        "detail": d.aventure.detail,
                        "points": d.aventure.points,
                        "problemes": d.aventure.problemes,
                        "temps_reference_minutes": d.aventure.temps_reference_minutes,
                        "meilleur": rows[d.id].best_score if d.id in rows else 0,
                        "corriges": rows[d.id].best_fixed if d.id in rows else 0,
                        "resolu": bool(d.id in rows and rows[d.id].solved_at),
                    }
                    for d in defis
                    if d.aventure.ville == t.id
                ],
            }
            for t in towns.values()
        ],
    }


@router.get("/defis/{code}")
def read_challenge(
    code: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Indices déjà achetés et explication (révélée une fois le défi résolu) ; l'énoncé vient de /labs/{code}."""
    version = user_version(db, user)
    lab = request.app.state.lab_catalog.get(code)
    if lab is None or lab.kind != "aventure" or version not in lab.versions:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Défi introuvable")
    row = db.get(AdventureProgress, (user.id, code, version))
    hints = row.hints_used if row else 0
    return {
        "code": code,
        "indices": list(lab.aventure.indices[:hints]),
        "nb_indices": len(lab.aventure.indices),
        "resolu": bool(row and row.solved_at),
        "explication": lab.aventure.explication if row and row.solved_at else None,
    }


@router.post("/defis/{code}/indice", dependencies=[Depends(require_csrf)])
def take_hint(
    code: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    version = user_version(db, user)
    lab = request.app.state.lab_catalog.get(code)
    if lab is None or lab.kind != "aventure" or version not in lab.versions:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Défi introuvable")
    points = adventure.total_points(db, user, version)
    if not adventure.is_unlocked(request.app.state.towns, lab.aventure.ville, points):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Cette ville n'est pas encore débloquée")
    row = db.get(AdventureProgress, (user.id, code, version))
    if row is None:
        row = AdventureProgress(user_id=user.id, code=code, odoo_version=version, hints_used=0)
        db.add(row)
    if row.hints_used < len(lab.aventure.indices):
        row.hints_used += 1
        db.commit()
    return {"indices": list(lab.aventure.indices[: row.hints_used]), "nb_indices": len(lab.aventure.indices)}
