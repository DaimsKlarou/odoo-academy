"""Déblocage des labs : un lab s'ouvre quand le cours de son module est terminé ou le test de niveau réussi.

Réussir le test de niveau valide toutes les leçons du module (routers/academie.py, submit_test) : une seule règle,
« toutes les leçons du module sont validées pour la version d'Odoo de l'apprenant », couvre donc les deux chemins.
Les défis d'Aventure gardent leur propre déblocage, par points (routers/labs.py, _check_adventure_unlocked).
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.academie import Courses
from app.labs.catalog import LabDefinition
from app.models import LessonProgress

LOCKED_MESSAGE = "Ce lab se débloque quand vous avez terminé le cours du module ou réussi son test de niveau."


def unlocked_modules(db: Session, user_id: uuid.UUID, version: str, courses: Courses) -> set[str]:
    """Modules dont toutes les leçons sont validées pour cette version d'Odoo (un module sans leçon reste fermé)."""
    validated = set(
        db.scalars(
            select(LessonProgress.lesson_id).where(
                LessonProgress.user_id == user_id,
                LessonProgress.odoo_version == version,
                LessonProgress.validated_at.is_not(None),
            )
        )
    )
    by_module: dict[str, list[str]] = {}
    for lesson in courses.lessons.values():
        by_module.setdefault(lesson.module, []).append(lesson.id)
    return {module for module, ids in by_module.items() if all(lesson_id in validated for lesson_id in ids)}


def lab_unlocked(db: Session, user_id: uuid.UUID, version: str, courses: Courses, lab: LabDefinition) -> bool:
    if lab.kind != "lab":
        return True
    return lab.module in unlocked_modules(db, user_id, version, courses)
