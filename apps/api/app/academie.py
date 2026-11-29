"""Académie : leçons et tests de niveau (content/cours/<module>/*.yaml).

Les bonnes réponses ne quittent jamais le serveur ; la correction est faite ici (règle 10).
"""

from dataclasses import dataclass
from pathlib import Path

import yaml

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
    lab: str | None = None


@dataclass(frozen=True)
class Courses:
    lessons: dict[str, Lesson]
    test_banks: dict[str, tuple[Question, ...]]  # module -> banque du test de niveau débutant

    def module_lessons(self, module: str) -> list[Lesson]:
        return sorted((les for les in self.lessons.values() if les.module == module), key=lambda les: les.ordre)


def _question(raw: dict) -> Question:
    question = Question(
        id=str(raw["id"]),
        enonce=raw["enonce"],
        choix=tuple(str(c) for c in raw["choix"]),
        reponse=int(raw["reponse"]),
        explication=raw.get("explication", ""),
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
            bank = tuple(_question(q) for q in raw["questions"])
            if len(bank) < TEST_QUESTIONS:
                raise ValueError(f"{path} : au moins {TEST_QUESTIONS} questions sont nécessaires")
            banks[raw["module"]] = bank
            continue
        lesson = Lesson(
            id=raw["id"],
            module=raw["module"],
            niveau=raw["niveau"],
            ordre=int(raw["ordre"]),
            titre=raw["titre"],
            duree_minutes=int(raw["duree_minutes"]),
            xp=int(raw["xp"]),
            contenu=raw["contenu"],
            questions=tuple(_question(q) for q in raw["questions"]),
            lab=raw.get("lab"),
        )
        if lesson.id in lessons:
            raise ValueError(f"{path} : identifiant de leçon en double {lesson.id}")
        lessons[lesson.id] = lesson
    return Courses(lessons=lessons, test_banks=banks)
