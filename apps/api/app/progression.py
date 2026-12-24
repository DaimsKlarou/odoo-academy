"""Progression vers le grade suivant : modules validés et alerte « entretien disponible ».

Le grade n'est jamais donné automatiquement (app/domain/grades.py). Quand l'apprenant atteint l'XP du grade suivant,
la cloche le prévient une fois (« entretien_pret »), avec les modules qu'il lui reste à valider. Sans cette alerte,
rien ne lui disait qu'il fallait encore passer l'entretien.
"""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.academie import Courses
from app.domain.grades import next_grade
from app.models import LessonProgress, Notification, User
from app.notifications import notify


def module_validated(db: Session, user: User, version: str, courses: Courses, module: str, cible: int) -> bool:
    """Vrai si toutes les leçons du module à la portée de cette cible sont validées (jamais celles d'au-dessus)."""
    lessons = courses.module_lessons(module, cible)
    if not lessons:
        return False
    validated = db.scalar(
        select(func.count())
        .select_from(LessonProgress)
        .where(
            LessonProgress.user_id == user.id,
            LessonProgress.odoo_version == version,
            LessonProgress.lesson_id.in_([les.id for les in lessons]),
            LessonProgress.validated_at.is_not(None),
        )
    )
    return validated == len(lessons)


def notify_if_grade_ready(
    db: Session, user: User, version: str, interviews: dict, courses: Courses, now: datetime
) -> None:
    """Ajoute l'alerte à la transaction en cours si l'XP du grade suivant est atteinte et qu'elle n'a pas déjà été
    envoyée pour ce grade (dans l'historique de 30 jours de la cloche). Le commit est celui de l'appelant."""
    target = next_grade(user.grade_level)
    if target is None or user.xp < target.xp_required:
        return
    already = db.scalars(
        select(Notification.payload).where(Notification.user_id == user.id, Notification.kind == "entretien_pret")
    ).all()
    if any((payload or {}).get("grade") == target.level for payload in already):
        return
    interview = interviews.get(target.level)
    required = interview.modules_requis if interview else ()
    missing = [m for m in required if not module_validated(db, user, version, courses, m, target.level)]
    notify(
        db,
        user.id,
        "entretien_pret",
        {
            "grade": target.level,
            "titre": target.title,
            "disponible": interview is not None,
            "version_ok": interview is not None and version in interview.versions,
            "versions": list(interview.versions) if interview else [],
            "modules_manquants": missing,
        },
        now,
    )
