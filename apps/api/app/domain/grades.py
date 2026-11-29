"""Échelle des grades (source : docs/produit/mecaniques.md, section 2)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Grade:
    level: int
    title: str
    xp_required: int


GRADES: tuple[Grade, ...] = (
    Grade(0, "Étudiant", 0),
    Grade(1, "Stagiaire Odoo", 0),
    Grade(2, "Consultant fonctionnel junior", 1_500),
    Grade(3, "Développeur Odoo junior", 4_000),
    Grade(4, "Consultant-développeur confirmé", 7_500),
    Grade(5, "Expert technique", 11_000),
    Grade(6, "Ingénieur DevOps Odoo", 15_000),
    Grade(7, "Responsable SI / architecte Odoo", 30_000),
)
MAX_LEVEL = GRADES[-1].level


def grade_for_level(level: int) -> Grade:
    return GRADES[max(0, min(level, MAX_LEVEL))]


def next_grade(level: int) -> Grade | None:
    return GRADES[level + 1] if level < MAX_LEVEL else None


def xp_condition_met(xp: int, level: int) -> bool:
    """Vrai quand l'XP suffit pour le grade suivant.

    Le grade n'est jamais attribué automatiquement : il faut encore valider les modules requis et réussir
    l'entretien d'embauche (à venir).
    """
    target = next_grade(level)
    return target is not None and xp >= target.xp_required
