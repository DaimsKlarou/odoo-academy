"""Déblocage des labs : un lab s'ouvre quand le cours est terminé jusqu'à la cible du lab, ou le test de niveau réussi.

Réussir le test de niveau valide les leçons du module à la portée de l'apprenant (routers/academie.py, submit_test) :
une seule règle, « toutes les leçons du module jusqu'à la cible du lab sont validées pour la version d'Odoo de
l'apprenant », couvre donc les deux chemins. Un lab n'attend jamais une leçon d'une cible supérieure à la sienne.
Les défis d'Aventure gardent leur propre déblocage, par points (routers/labs.py, _check_adventure_unlocked).
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.academie import Courses
from app.labs.catalog import LabDefinition
from app.models import LessonProgress

LOCKED_MESSAGE = "Ce lab se débloque quand vous avez terminé le cours du module ou réussi son test de niveau."


def validated_lessons(db: Session, user_id: uuid.UUID, version: str) -> set[str]:
    return set(
        db.scalars(
            select(LessonProgress.lesson_id).where(
                LessonProgress.user_id == user_id,
                LessonProgress.odoo_version == version,
                LessonProgress.validated_at.is_not(None),
            )
        )
    )


def is_unlocked(lab: LabDefinition, courses: Courses, validated: set[str]) -> bool:
    if lab.kind != "lab":
        return True
    lessons = courses.module_lessons(lab.module, lab.cible)
    return bool(lessons) and all(les.id in validated for les in lessons)  # un module sans leçon reste fermé


def lab_unlocked(db: Session, user_id: uuid.UUID, version: str, courses: Courses, lab: LabDefinition) -> bool:
    return is_unlocked(lab, courses, validated_lessons(db, user_id, version))
