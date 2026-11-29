"""Échelle des grades (source : docs/produit/mecaniques.md, section 2)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Grade:
    level: int
    title: str
    xp_required: int
    code: str  # trois lettres, dans le numéro des certificats (OA-19-2026-STG-00001)


GRADES: tuple[Grade, ...] = (
    Grade(0, "Étudiant", 0, "ETU"),
    Grade(1, "Stagiaire Odoo", 0, "STG"),
    Grade(2, "Consultant fonctionnel junior", 1_500, "CFJ"),
    Grade(3, "Développeur Odoo junior", 4_000, "DOJ"),
    Grade(4, "Consultant-développeur confirmé", 7_500, "CDC"),
    Grade(5, "Expert technique", 11_000, "EXT"),
    Grade(6, "Ingénieur DevOps Odoo", 15_000, "DVO"),
    Grade(7, "Responsable SI / architecte Odoo", 30_000, "RSI"),
)
MAX_LEVEL = GRADES[-1].level


def grade_for_level(level: int) -> Grade:
    return GRADES[max(0, min(level, MAX_LEVEL))]


def next_grade(level: int) -> Grade | None:
    return GRADES[level + 1] if level < MAX_LEVEL else None


def xp_condition_met(xp: int, level: int) -> bool:
    """Vrai quand l'XP suffit pour le grade suivant.

    Le grade n'est jamais attribué automatiquement : il faut encore valider les modules requis et réussir
    l'entretien d'embauche (app/routers/entretiens.py).
    """
    target = next_grade(level)
    return target is not None and xp >= target.xp_required
