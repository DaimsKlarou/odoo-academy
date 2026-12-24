"""Entretiens d'embauche (un par grade) et certificats (docs/produit/mecaniques.md, sections 2 et 9).

Quatre épreuves notées sur 100 : questions techniques, exercice pratique chronométré dans un lab, mise en
situation client, échange avec le recruteur (questions ouvertes notées par mots-clés). Réussite : 70 % de
moyenne **et** au moins 50 % à chaque épreuve. Toute la correction est faite ici (règle 10).
"""

import unicodedata
from dataclasses import dataclass
from pathlib import Path

import yaml

from app.academie import Question, _question
from app.labs.catalog import ODOO_VERSIONS

INTERVIEW_PASS = 70  # moyenne des 4 épreuves
EPREUVE_MIN = 50  # minimum par épreuve
INTERVIEW_MINUTES = 120  # durée maximale de l'entretien complet
INTERVIEW_COOLDOWN_HOURS = 48
INTERVIEW_XP = 500  # docs/produit/notifications-progression.md
ORAL_MAX_CHARS = 2000

EPREUVES = ("technique", "pratique", "situation", "oral")
EPREUVE_LABELS = {
    "technique": "Questions techniques",
    "pratique": "Exercice pratique dans un lab",
    "situation": "Mise en situation client",
    "oral": "Échange avec le recruteur",
}


@dataclass(frozen=True)
class OralQuestion:
    id: str
    enonce: str
    mots_cles: tuple[tuple[str, ...], ...]  # chaque groupe vaut un point ; un mot du groupe suffit


@dataclass(frozen=True)
class Interview:
    grade: int
    modules_requis: tuple[str, ...]
    recruteur: dict
    technique_tirage: int
    technique: tuple[Question, ...]
    pratique_lab: str
    pratique_minutes: int
    situation_client: str
    situation_interlocuteur: str
    situation_ticket: str
    situation: tuple[Question, ...]
    oral: tuple[OralQuestion, ...]
    # Versions d'Odoo où l'entretien se passe : celles du lab de l'épreuve pratique (tests/test_entretiens.py).
    versions: tuple[str, ...] = ODOO_VERSIONS


def normalize(text: str) -> str:
    """Minuscules sans accents : « Sociétés » et « societes » se valent pour la correction par mots-clés."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def load_interviews(content_dir: Path) -> dict[int, Interview]:
    interviews: dict[int, Interview] = {}
    for path in sorted((content_dir / "entretiens").glob("grade-*.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        technique = tuple(_question(q, raw["grade"]) for q in raw["technique"]["questions"])
        tirage = int(raw["technique"]["tirage"])
        if len(technique) < tirage:
            raise ValueError(f"{path} : {tirage} questions techniques demandées, {len(technique)} disponibles")
        interview = Interview(
            grade=int(raw["grade"]),
            modules_requis=tuple(raw.get("modules_requis", [])),
            recruteur=dict(raw["recruteur"]),
            technique_tirage=tirage,
            technique=technique,
            pratique_lab=raw["pratique"]["lab"],
            pratique_minutes=int(raw["pratique"]["minutes"]),
            situation_client=raw["situation"]["client"],
            situation_interlocuteur=raw["situation"]["interlocuteur"],
            situation_ticket=raw["situation"]["ticket"],
            situation=tuple(_question(q, raw["grade"]) for q in raw["situation"]["questions"]),
            oral=tuple(
                OralQuestion(
                    id=str(q["id"]),
                    enonce=q["enonce"],
                    mots_cles=tuple(tuple(normalize(str(m)) for m in group) for group in q["mots_cles"]),
                )
                for q in raw["oral"]["questions"]
            ),
            versions=tuple(str(v) for v in raw.get("versions", ODOO_VERSIONS)),
        )
        if interview.grade in interviews:
            raise ValueError(f"{path} : entretien du grade {interview.grade} en double")
        interviews[interview.grade] = interview
    return interviews


def score_oral(question: OralQuestion, answer: str) -> tuple[int, list[bool]]:
    """Pourcentage de groupes de mots-clés présents dans la réponse, et le détail par groupe."""
    text = normalize(answer[:ORAL_MAX_CHARS])
    hits = [any(word in text for word in group) for group in question.mots_cles]
    return round(100 * sum(hits) / len(hits)), hits


def outcome(scores: dict[str, int]) -> tuple[int, bool]:
    """Moyenne des 4 épreuves (une épreuve non passée vaut 0) et réussite."""
    values = [scores.get(name) or 0 for name in EPREUVES]
    total = round(sum(values) / len(values))
    return total, total >= INTERVIEW_PASS and all(v >= EPREUVE_MIN for v in values)


def mention(total: int) -> str:
    if total >= 90:
        return "Très bien"
    if total >= 80:
        return "Bien"
    return "Passable"


def certificate_number(version: str, year: int, grade_code: str, sequence: int) -> str:
    """Ex. OA-19-2026-STG-00001 : version d'Odoo, année, grade, numéro d'ordre."""
    return f"OA-{version}-{year}-{grade_code}-{sequence:05d}"
