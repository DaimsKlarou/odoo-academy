"""Cible d'un chapitre, d'une question ou d'un lab : le grade qu'il prépare.

L'apprenant voit les contenus du prochain grade et de tous les grades d'en dessous, jamais au-dessus : un stagiaire
n'a pas à étudier les droits d'accès pour avancer. Les codes sont ceux des fichiers de contenu (`cible: Jr`).
"""

from app.domain.grades import MAX_LEVEL
from app.models import Role, User

CIBLES: dict[str, int] = {"Stg": 1, "Jr": 2, "Dev": 3, "Conf": 4, "Exp": 5, "DevOps": 6, "RSI": 7}


def parse_cible(raw: dict, source: object) -> int:
    """Niveau de la cible déclarée ; une cible absente ou inconnue empêche le chargement du contenu."""
    code = raw.get("cible")
    if code not in CIBLES:
        raise ValueError(f"{source} : cible absente ou inconnue ({code}), attendu : {', '.join(CIBLES)}")
    return CIBLES[code]


def cible_max(user: User) -> int:
    """Cible la plus haute ouverte à cet utilisateur : son prochain grade (tout, pour l'équipe pédagogique)."""
    if user.role != Role.APPRENANT:
        return MAX_LEVEL
    return min(user.grade_level + 1, MAX_LEVEL)
