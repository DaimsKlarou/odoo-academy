"""Questionnaire d'orientation et parcours recommandé (docs/produit/orientation.md)."""

from dataclasses import asdict
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, get_now, require_csrf
from app.domain import parcours
from app.domain.activity import MAX_DAILY_GOAL_MINUTES, MIN_DAILY_GOAL_MINUTES
from app.models import LearnerProfile, User
from app.schemas import StrictModel

router = APIRouter(tags=["orientation"])

Niveau = Literal["aucun", "debutant", "intermediaire", "avance"]


class Niveaux(StrictModel):
    odoo: Niveau
    python: Niveau
    sql: Niveau
    linux: Niveau


class ProfileIn(StrictModel):
    version: Literal["17", "18", "19", "inconnue"]
    objectif: Literal["certification", "nouveau_metier", "poste_actuel", "projet_entreprise"]
    poste: Literal["consultant", "developpeur", "devops", "responsable_si"]
    niveaux: Niveaux
    modules_prioritaires: list[str] = Field(default_factory=list, max_length=13)
    secteur: Literal["distribution", "industrie", "btp", "services", "commerce_en_ligne", "autre"]
    minutes_par_jour: int = Field(ge=MIN_DAILY_GOAL_MINUTES, le=MAX_DAILY_GOAL_MINUTES)

    @field_validator("modules_prioritaires")
    @classmethod
    def _known_modules(cls, value: list[str]) -> list[str]:
        unknown = [code for code in value if code not in parcours.MODULE_CODES]
        if unknown:
            raise ValueError(f"Modules inconnus : {', '.join(unknown)}")
        return list(dict.fromkeys(value))


class ProfileOut(BaseModel):
    version: str
    odoo_version: str
    objectif: str
    poste: str
    niveaux: dict
    modules_prioritaires: list[str]
    secteur: str
    minutes_par_jour: int


def _profile_out(profile: LearnerProfile, user: User) -> ProfileOut:
    return ProfileOut(
        version=profile.version_choice,
        odoo_version=profile.odoo_version,
        objectif=profile.objectif,
        poste=profile.poste,
        niveaux=profile.niveaux,
        modules_prioritaires=profile.modules_prioritaires,
        secteur=profile.secteur,
        minutes_par_jour=user.daily_goal_minutes,
    )


def _profile_or_404(db: Session, user: User) -> LearnerProfile:
    profile = db.get(LearnerProfile, user.id)
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Questionnaire d'orientation non rempli")
    return profile


@router.get("/me/profile", response_model=ProfileOut)
def read_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> ProfileOut:
    return _profile_out(_profile_or_404(db, user), user)


@router.put("/me/profile", response_model=ProfileOut, dependencies=[Depends(require_csrf)])
def save_profile(
    body: ProfileIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> ProfileOut:
    version, _ = parcours.choisir_version(body.version)
    profile = db.get(LearnerProfile, user.id) or LearnerProfile(user_id=user.id, created_at=now)
    profile.version_choice = body.version
    profile.odoo_version = version
    profile.objectif = body.objectif
    profile.poste = body.poste
    profile.niveaux = body.niveaux.model_dump()
    profile.modules_prioritaires = body.modules_prioritaires
    profile.secteur = body.secteur
    profile.updated_at = now
    user.daily_goal_minutes = body.minutes_par_jour  # l'objectif quotidien suit le temps disponible
    db.add(profile)
    db.commit()
    return _profile_out(profile, user)


@router.get("/me/parcours")
def read_parcours(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    profile = _profile_or_404(db, user)
    recommandation = parcours.recommander(
        profile.version_choice,
        profile.objectif,
        profile.poste,
        profile.niveaux,
        profile.modules_prioritaires,
        profile.secteur,
    )
    return asdict(recommandation)
