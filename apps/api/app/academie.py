"""Académie : leçons et tests de niveau (content/cours/<module>/*.yaml).

Les bonnes réponses ne quittent jamais le serveur ; la correction est faite ici (règle 10).
"""

from dataclasses import dataclass
from pathlib import Path

import yaml

from app.domain.cibles import parse_cible

LESSON_PASS_RATIO = 0.7  # 70 % de bonnes réponses pour valider une leçon
TEST_QUESTIONS = 15
TEST_PASS = 12
TEST_MINUTES = 20
TEST_COOLDOWN_MINUTES = 30


@dataclass(frozen=True)
class Question:
    id: str
    enonce: str
    choix: tuple[str, ...]
    reponse: int
    explication: str = ""
    cible: int = 1  # niveau du grade préparé : une question ne dépasse jamais la cible de l'apprenant


@dataclass(frozen=True)
class Lesson:
    id: str
    module: str
    niveau: str
    ordre: int
    titre: str
    duree_minutes: int
    xp: int
    contenu: str
    questions: tuple[Question, ...]
    cible: int  # niveau du grade préparé (domain/cibles.py)
    lab: str | None = None


@dataclass(frozen=True)
class Courses:
    lessons: dict[str, Lesson]
    test_banks: dict[str, tuple[Question, ...]]  # module -> banque du test de niveau débutant

    def module_lessons(self, module: str, cible: int | None = None) -> list[Lesson]:
        """Leçons du module jusqu'à cette cible incluse (toutes par défaut), des plus accessibles aux plus avancées."""
        return sorted(
            (les for les in self.lessons.values() if les.module == module and (cible is None or les.cible <= cible)),
            key=lambda les: (les.cible, les.ordre),
        )

    def test_bank(self, module: str, cible: int) -> tuple[Question, ...]:
        """Questions du test de niveau à la portée de cette cible ; vide s'il n'y en a pas assez pour un tirage."""
        bank = tuple(q for q in self.test_banks.get(module, ()) if q.cible <= cible)
        return bank if len(bank) >= TEST_QUESTIONS else ()


def _question(raw: dict, cible: int) -> Question:
    question = Question(
        id=str(raw["id"]),
        enonce=raw["enonce"],
        choix=tuple(str(c) for c in raw["choix"]),
        reponse=int(raw["reponse"]),
        explication=raw.get("explication", ""),
        cible=cible,
    )
    if not 0 <= question.reponse < len(question.choix):
        raise ValueError(f"Question {question.id} : index de bonne réponse invalide")
    return question


def load_courses(content_dir: Path) -> Courses:
    lessons: dict[str, Lesson] = {}
    banks: dict[str, tuple[Question, ...]] = {}
    for path in sorted((content_dir / "cours").glob("*/*.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        if path.name == "test-niveau.yaml":
            # Cible de la banque, sauf pour une question qui déclare la sienne (ex. droits d'accès : Conf).
            default = parse_cible(raw, path)
            bank = tuple(_question(q, parse_cible(q, path) if "cible" in q else default) for q in raw["questions"])
            if len(bank) < TEST_QUESTIONS:
                raise ValueError(f"{path} : au moins {TEST_QUESTIONS} questions sont nécessaires")
            banks[raw["module"]] = bank
            continue
        cible = parse_cible(raw, path)
        lesson = Lesson(
            id=raw["id"],
            module=raw["module"],
            niveau=raw["niveau"],
            ordre=int(raw["ordre"]),
            titre=raw["titre"],
            duree_minutes=int(raw["duree_minutes"]),
            xp=int(raw["xp"]),
            contenu=raw["contenu"],
            questions=tuple(_question(q, cible) for q in raw["questions"]),
            cible=cible,
            lab=raw.get("lab"),
        )
        if lesson.id in lessons:
            raise ValueError(f"{path} : identifiant de leçon en double {lesson.id}")
        lessons[lesson.id] = lesson
    return Courses(lessons=lessons, test_banks=banks)
