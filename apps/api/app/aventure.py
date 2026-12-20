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


LOCKED_MESSAGE = "Cette étape s'ouvre quand le défi de l'étape précédente est validé par ses tests."

# Emprise d'Abidjan (longitude, latitude) : une étape placée hors de la ville est une erreur de saisie.
ABIDJAN_BOUNDS = ((-4.20, 5.18), (-3.80, 5.48))


@dataclass(frozen=True)
class Town:
    """Une étape de l'ascension d'Abidjan (content/aventure/villes.yaml), liée aux défis de même numéro."""

    id: int
    entreprise: str  # fictive
    quartier: str  # réel
    coordonnees: tuple[float, float]  # longitude, latitude
    altitude: int  # ordre de l'ascension (mètres), strictement croissante
    theme: str
    contexte: str = ""
    problematiques: tuple[str, ...] = ()
    attendu: str = ""
    livrable: str = ""
    defi_etude: str | None = None  # défi qui porte l'étude de cas complète, s'il est prêt


def load_towns(content_dir: Path) -> dict[int, Town]:
    path = content_dir / "aventure" / "villes.yaml"
    if not path.exists():
        return {}
    towns: dict[int, Town] = {}
    (west, south), (east, north) = ABIDJAN_BOUNDS
    for raw in yaml.safe_load(path.read_text(encoding="utf-8"))["etapes"]:
        lon, lat = (float(v) for v in raw["coordonnees"])
        if not (west <= lon <= east and south <= lat <= north):
            raise ValueError(f"{path} : l'étape {raw['id']} est hors d'Abidjan ({lon}, {lat})")
        town = Town(
            int(raw["id"]),
            raw["entreprise"],
            raw["quartier"],
            (lon, lat),
            int(raw["altitude"]),
            raw["theme"],
            contexte=str(raw.get("contexte", "")).strip(),
            problematiques=tuple(str(p) for p in raw.get("problematiques", [])),
            attendu=str(raw.get("attendu", "")).strip(),
            livrable=str(raw.get("livrable", "")).strip(),
            defi_etude=raw.get("defi_etude"),
        )
        if towns and (town.id <= max(towns) or town.altitude <= towns[max(towns)].altitude):
            raise ValueError(f"{path} : les étapes doivent monter (numéro et altitude croissants) à l'étape {town.id}")
        towns[town.id] = town
    return towns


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


def solved_towns(db: Session, user: User, version: str, catalog: dict) -> set[int]:
    """Étapes dont chaque défi (dans la version d'Odoo de l'apprenant) a été validé par son correcteur automatique.

    `solved_at` n'est posé que lorsque tous les problèmes sont corrigés sans rien casser (labs/service.py) : c'est
    la preuve par les tests, quelle que soit la méthode suivie par l'apprenant.
    """
    solved = set(
        db.scalars(
            select(AdventureProgress.code).where(
                AdventureProgress.user_id == user.id,
                AdventureProgress.odoo_version == version,
                AdventureProgress.solved_at.is_not(None),
            )
        )
    )
    by_town: dict[int, list[str]] = {}
    for lab in catalog.values():
        if lab.kind == "aventure" and version in lab.versions:
            by_town.setdefault(lab.aventure.ville, []).append(lab.id)
    return {town for town, codes in by_town.items() if all(code in solved for code in codes)}


def is_unlocked(towns: dict[int, Town], town_id: int, solved: set[int]) -> bool:
    """La première étape est ouverte ; chacune des suivantes s'ouvre quand la précédente est validée."""
    if town_id not in towns:
        return False
    previous = [t for t in towns if t < town_id]
    return not previous or max(previous) in solved


def town_status(towns: dict[int, Town], town_id: int, solved: set[int]) -> str:
    if town_id in solved:
        return "terminee"
    return "active" if is_unlocked(towns, town_id, solved) else "verrouillee"
