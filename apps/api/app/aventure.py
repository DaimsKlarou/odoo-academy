"""Mode Aventure : labs sur mesure à explorer dans une vraie instance Odoo (content/aventure).

Chaque défi est un lab (voir app/labs) dont le scénario (anomalies à trouver) est injecté au démarrage. Plus on
gravit la montagne, moins l'énoncé est détaillé : jusqu'au dossier client complet, sans aucune piste. Le score
dépend des problèmes corrigés et du temps ; tout est calculé ici, côté serveur (règle 10).
"""

from dataclasses import dataclass
from pathlib import Path

import yaml
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.labs.grading import CheckResult
from app.models import AdventureProgress, User

HINT_PENALTY_RATIO = 0.08  # part des points perdue par indice utilisé
MIN_TIME_FACTOR = 0.4  # le temps ne retire jamais plus de 60 % des points
COLLATERAL_FACTOR = 0.7  # un contrôle « garde » en échec (données cassées) retire 30 % des points
PROTECTION_PREFIX = "garde"  # codes des vérifications qui protègent contre les corrections destructrices


@dataclass(frozen=True)
class Town:
    id: int
    nom: str
    altitude: str
    seuil: int  # points d'aventure à totaliser pour débloquer la ville
    ambiance: str


def load_towns(content_dir: Path) -> dict[int, Town]:
    path = content_dir / "aventure" / "villes.yaml"
    if not path.exists():
        return {}
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))["villes"]
    return {t["id"]: Town(t["id"], t["nom"], t["altitude"], int(t["seuil"]), t["ambiance"]) for t in raw}


def time_factor(seconds: float, reference_minutes: int) -> float:
    """1,0 jusqu'au temps de référence, puis dégradation linéaire jusqu'à 0,4 à trois fois ce temps."""
    reference = reference_minutes * 60
    if seconds <= reference:
        return 1.0
    return max(MIN_TIME_FACTOR, 1 - (1 - MIN_TIME_FACTOR) * (seconds - reference) / (2 * reference))


def compute_score(
    points: int, fixed: int, total: int, seconds: float, reference_minutes: int, hints: int, collateral: bool
) -> int:
    """Points du défi × part des problèmes corrigés × facteur de temps, moins les indices (plancher : 10 %)."""
    if fixed <= 0 or total <= 0:
        return 0
    share = points * fixed / total
    score = share * time_factor(seconds, reference_minutes) - points * HINT_PENALTY_RATIO * hints
    if collateral:
        score *= COLLATERAL_FACTOR
    return max(round(score), round(share * 0.1))


def split_results(results: list[CheckResult]) -> tuple[list[CheckResult], list[CheckResult]]:
    """(problèmes, protections) d'après le préfixe du code de chaque vérification."""
    problems = [r for r in results if not r.code.startswith(PROTECTION_PREFIX)]
    guards = [r for r in results if r.code.startswith(PROTECTION_PREFIX)]
    return problems, guards


def present_results(detail: int, results: list[CheckResult]) -> list[CheckResult]:
    """Ce que voit l'aventurier : de moins en moins d'indications à mesure que l'on monte (détail 1 à 4)."""
    shown = []
    problems, guards = split_results(results)
    for index, result in enumerate(problems, 1):
        if detail <= 2:
            shown.append(result)  # libellé et explication de l'échec
        else:
            shown.append(CheckResult(result.code, f"Problème {index}", result.passed, ""))
    for guard in guards:
        if not guard.passed:  # une protection n'apparaît que si l'aventurier a cassé quelque chose
            shown.append(guard)
    return shown


def total_points(db: Session, user: User, version: str) -> int:
    return (
        db.scalar(
            select(func.coalesce(func.sum(AdventureProgress.best_score), 0)).where(
                AdventureProgress.user_id == user.id, AdventureProgress.odoo_version == version
            )
        )
        or 0
    )


def is_unlocked(towns: dict[int, Town], town_id: int, points: int) -> bool:
    town = towns.get(town_id)
    return town is not None and points >= town.seuil
