"""Académie : leçons corrigées côté serveur et tests de niveau par module."""

import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import yaml
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.academie import (
    LESSON_PASS_RATIO,
    TEST_COOLDOWN_MINUTES,
    TEST_MINUTES,
    TEST_PASS,
    TEST_QUESTIONS,
    Courses,
)
from app.db import get_db
from app.deps import get_current_user, get_now, require_csrf
from app.domain import deblocage
from app.models import LessonProgress, PlacementAttempt, User
from app.progression import notify_if_grade_ready
from app.routers.labs import user_version

router = APIRouter(prefix="/academie", tags=["académie"])
_random = random.SystemRandom()
APERCU_FILE = Path("apercu") / "applications-hors-formation.yaml"


def load_apercu(content_dir: Path) -> dict | None:
    """Aperçu des applications Odoo hors programme : lu une fois au démarrage, servi tel quel (contenu statique).

    Le lien de documentation de chaque application est calculé ici (base officielle + chemin relatif)
    pour que le front n'ait aucune URL à assembler. Comme les fiches, un dossier de contenu sans ce fichier
    (jeux de contenu réduits des tests) ne bloque pas le démarrage : la route répond alors 404.
    """
    path = content_dir / APERCU_FILE
    if not path.exists():
        return None
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    base = raw["documentation"]["base"]
    familles = [
        {
            "id": famille["id"],
            "titre": famille["titre"],
            "resume": famille["resume"],
            "applications": [
                {
                    "nom": app["nom"],
                    "technique": app["technique"],
                    "edition": app["edition"],
                    "resume": app["resume"],
                    "lien": app.get("lien"),
                    "doc_url": base + app["doc"] if app.get("doc") else None,
                }
                for app in famille["applications"]
            ],
        }
        for famille in raw["familles"]
    ]
    return {
        "titre": raw["titre"],
        "introduction": raw["introduction"].strip(),
        "couvertes": raw["couvertes"],
        "transverses": raw["transverses"],
        "runbot": raw["runbot"],
        "documentation": {"url": raw["documentation"]["url"], "resume": raw["documentation"]["resume"]},
        "familles": familles,
    }


class AnswersIn(BaseModel):
    answers: dict[str, int] = Field(max_length=50)


def _courses(request: Request) -> Courses:
    return request.app.state.courses


def _visible_lab(db: Session, user: User, courses: Courses, lesson) -> str | None:
    """Le lab d'une leçon n'est montré qu'une fois le cours du module terminé ou son test de niveau réussi."""
    if lesson.lab is None:
        return None
    unlocked = deblocage.unlocked_modules(db, user.id, user_version(db, user), courses)
    return lesson.lab if lesson.module in unlocked else None


def _progress(db: Session, user: User, version: str) -> dict[str, LessonProgress]:
    rows = db.scalars(
        select(LessonProgress).where(LessonProgress.user_id == user.id, LessonProgress.odoo_version == version)
    )
    return {row.lesson_id: row for row in rows}


def _last_attempt(db: Session, user: User, module: str, version: str) -> PlacementAttempt | None:
    return db.scalar(
        select(PlacementAttempt)
        .where(
            PlacementAttempt.user_id == user.id,
            PlacementAttempt.module == module,
            PlacementAttempt.odoo_version == version,
        )
        .order_by(PlacementAttempt.started_at.desc())
        .limit(1)
    )


RADAR_AXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("fondations", "Fondations", ("architecture", "python", "orm", "postgresql", "api-rest")),
    ("commerce", "Ventes et achats", ("contacts", "crm", "ventes", "achats", "pos")),
    ("logistique", "Stock et fabrication", ("inventaire", "fabrication")),
    ("compta", "Comptabilité", ("compta",)),
    ("rh", "RH et paie", ("employes", "conges", "presence", "recrutement", "paie")),
    ("technique", "Technique", ("modules-sur-mesure", "controleurs", "owl", "debogage", "devops", "securite")),
)


@router.get("/apercu", dependencies=[Depends(get_current_user)])
def apercu(request: Request) -> dict:
    """Les applications Odoo que la formation n'approfondit pas (réservé aux utilisateurs connectés)."""
    if request.app.state.apercu is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aperçu indisponible.")
    return request.app.state.apercu


@router.get("/radar")
def radar(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    courses: Courses = Depends(_courses),
) -> dict:
    """Radar de compétences : part des leçons validées dans chaque domaine (pour la version d'Odoo de l'apprenant)."""
    progress = _progress(db, user, user_version(db, user))
    validated = {lesson_id for lesson_id, row in progress.items() if row.validated_at}
    axes = []
    for code, label, modules in RADAR_AXES:
        lessons = [les for les in courses.lessons.values() if les.module in modules]
        done = sum(1 for les in lessons if les.id in validated)
        axes.append(
            {"code": code, "label": label, "validees": done, "total": len(lessons),
             "pourcentage": round(100 * done / len(lessons)) if lessons else 0}
        )  # fmt: skip
    return {"axes": axes, "lecons_validees": len(validated), "lecons_total": len(courses.lessons)}


@router.get("")
def overview(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    courses: Courses = Depends(_courses),
) -> dict:
    version = user_version(db, user)
    progress = _progress(db, user, version)
    modules = sorted({lesson.module for lesson in courses.lessons.values()} | set(courses.test_banks))
    result = []
    for module in modules:
        lessons = courses.module_lessons(module)
        last = _last_attempt(db, user, module, version)
        cooldown = (
            last.finished_at + timedelta(minutes=TEST_COOLDOWN_MINUTES)
            if last and last.passed is False and last.finished_at
            else None
        )
        done = {les.id for les in lessons if progress.get(les.id) and progress[les.id].validated_at}
        module_validated = bool(lessons) and len(done) == len(lessons)
        result.append(
            {
                "module": module,
                "lessons": [
                    {
                        "id": les.id,
                        "titre": les.titre,
                        "ordre": les.ordre,
                        "duree_minutes": les.duree_minutes,
                        "xp": les.xp,
                        "lab": les.lab if module_validated else None,  # jamais de lien avant la fin du cours
                        "validated": les.id in done,
                        "best_score": progress[les.id].best_score if les.id in progress else None,
                    }
                    for les in lessons
                ],
                "module_validated": module_validated,
                "lab_locked": not module_validated and any(les.lab for les in lessons),
                "test": {
                    "available": module in courses.test_banks,
                    "passed": bool(last and last.passed),
                    "cooldown_until": cooldown if cooldown and cooldown > now else None,
                },
            }
        )
    return {"odoo_version": version, "modules": result}


SECONDS_PER_SLIDE = 8  # lecture minimale par diapositive
MAX_READ_SECONDS = 90


def slide_count(contenu: str) -> int:
    """Une diapositive de titre, puis une par intertitre « ## » du cours."""
    return 1 + sum(1 for line in contenu.splitlines() if line.startswith("## "))


def _progress_row(db: Session, user: User, lesson_id: str, version: str) -> LessonProgress:
    row = db.get(LessonProgress, (user.id, lesson_id, version))
    if row is None:
        row = LessonProgress(user_id=user.id, lesson_id=lesson_id, odoo_version=version, best_score=0, xp_awarded=0)
        db.add(row)
    return row


def _is_read(row: LessonProgress | None) -> bool:
    # Leçon validée par un test de niveau : considérée comme lue.
    return row is not None and (row.read_at is not None or row.validated_at is not None)


@router.get("/lecons/{lesson_id}")
def read_lesson(
    lesson_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    courses: Courses = Depends(_courses),
) -> dict:
    lesson = courses.lessons.get(lesson_id)
    if lesson is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leçon introuvable")
    row = _progress_row(db, user, lesson.id, user_version(db, user))
    if row.opened_at is None:
        row.opened_at = now
    db.commit()
    siblings = courses.module_lessons(lesson.module)
    index = next(i for i, les in enumerate(siblings) if les.id == lesson.id)
    return {
        "id": lesson.id,
        "module": lesson.module,
        "titre": lesson.titre,
        "duree_minutes": lesson.duree_minutes,
        "xp": lesson.xp,
        "lab": _visible_lab(db, user, courses, lesson),
        "contenu": lesson.contenu,
        "lu": _is_read(row),
        "lecture_minimale_secondes": min(SECONDS_PER_SLIDE * slide_count(lesson.contenu), MAX_READ_SECONDS),
        "precedente": siblings[index - 1].id if index > 0 else None,
        "suivante": siblings[index + 1].id if index + 1 < len(siblings) else None,
        "nb_questions": len(lesson.questions),
    }


@router.get("/lecons/{lesson_id}/exercices")
def lesson_exercises(
    lesson_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    courses: Courses = Depends(_courses),
) -> dict:
    """Exercices de la leçon : accessibles seulement une fois le cours lu en entier."""
    lesson = courses.lessons.get(lesson_id)
    if lesson is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leçon introuvable")
    if not _is_read(db.get(LessonProgress, (user.id, lesson.id, user_version(db, user)))):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Terminez d'abord le cours pour accéder aux exercices")
    siblings = courses.module_lessons(lesson.module)
    index = next(i for i, les in enumerate(siblings) if les.id == lesson.id)
    return {
        "id": lesson.id,
        "titre": lesson.titre,
        "module": lesson.module,
        "xp": lesson.xp,
        "lab": _visible_lab(db, user, courses, lesson),
        "suivante": siblings[index + 1].id if index + 1 < len(siblings) else None,
        # Les bonnes réponses ne sont jamais envoyées au navigateur.
        "questions": [{"id": q.id, "enonce": q.enonce, "choix": list(q.choix)} for q in lesson.questions],
    }


@router.post("/lecons/{lesson_id}/lue", dependencies=[Depends(require_csrf)])
def mark_read(
    lesson_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    courses: Courses = Depends(_courses),
) -> dict:
    """Enregistre la fin du cours, si le temps de lecture minimal s'est écoulé depuis l'ouverture."""
    lesson = courses.lessons.get(lesson_id)
    if lesson is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leçon introuvable")
    row = _progress_row(db, user, lesson.id, user_version(db, user))
    if not _is_read(row):
        needed = min(SECONDS_PER_SLIDE * slide_count(lesson.contenu), MAX_READ_SECONDS)
        if row.opened_at is None or (now - row.opened_at).total_seconds() < needed:
            raise HTTPException(status.HTTP_409_CONFLICT, "Prenez le temps de lire le cours avant de continuer.")
        row.read_at = now
        db.commit()
    return {"lu": True}


@router.post("/lecons/{lesson_id}/reponses", dependencies=[Depends(require_csrf)])
def answer_lesson(
    lesson_id: str,
    body: AnswersIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    courses: Courses = Depends(_courses),
) -> dict:
    lesson = courses.lessons.get(lesson_id)
    if lesson is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leçon introuvable")
    version = user_version(db, user)
    if not _is_read(db.get(LessonProgress, (user.id, lesson.id, version))):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Terminez d'abord le cours pour passer les exercices")
    results = [
        {
            "id": q.id,
            "correct": body.answers.get(q.id) == q.reponse,
            "bonne_reponse": q.reponse,
            "explication": q.explication,
        }
        for q in lesson.questions
    ]
    score = round(100 * sum(r["correct"] for r in results) / len(results))
    passed = score >= LESSON_PASS_RATIO * 100

    row = db.get(LessonProgress, (user.id, lesson.id, version)) or LessonProgress(
        user_id=user.id, lesson_id=lesson.id, odoo_version=version, best_score=0, xp_awarded=0
    )
    row.best_score = max(row.best_score or 0, score)
    awarded = 0
    if passed and row.validated_at is None:
        row.validated_at = now
        awarded = row.xp_awarded = lesson.xp  # XP une seule fois par leçon et par version
        user.xp += awarded
    db.add(row)
    if awarded:
        notify_if_grade_ready(db, user, version, request.app.state.interviews, courses, now)
    db.commit()
    # Le lab n'apparaît qu'avec la dernière leçon validée : jamais de raccourci vers un lab en cours de route.
    return {
        "score": score,
        "passed": passed,
        "results": results,
        "xp_awarded": awarded,
        "lab": _visible_lab(db, user, courses, lesson),
    }


@router.post("/modules/{module}/test", dependencies=[Depends(require_csrf)])
def start_test(
    module: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    courses: Courses = Depends(_courses),
) -> dict:
    bank = courses.test_banks.get(module)
    if bank is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pas de test de niveau pour ce module")
    version = user_version(db, user)
    last = _last_attempt(db, user, module, version)
    if last and last.finished_at is None and last.deadline > now:
        attempt = last  # tentative en cours : on la reprend
    else:
        if last and last.passed is False and last.finished_at:
            retry_at = last.finished_at + timedelta(minutes=TEST_COOLDOWN_MINUTES)
            if retry_at > now:
                minutes = int((retry_at - now).total_seconds() // 60) + 1
                raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"Nouvel essai possible dans {minutes} min.")
        drawn = _random.sample(list(bank), TEST_QUESTIONS)
        attempt = PlacementAttempt(
            user_id=user.id,
            module=module,
            odoo_version=version,
            # L'ordre des choix est mélangé : la position ne trahit pas la bonne réponse.
            questions=[{"id": q.id, "ordre": _random.sample(range(len(q.choix)), len(q.choix))} for q in drawn],
            started_at=now,
            deadline=now + timedelta(minutes=TEST_MINUTES),
        )
        db.add(attempt)
        db.commit()
    by_id = {q.id: q for q in bank}
    return {
        "attempt_id": attempt.id,
        "deadline": attempt.deadline,
        "pass_mark": TEST_PASS,
        "questions": [
            {
                "id": item["id"],
                "enonce": by_id[item["id"]].enonce,
                "choix": [by_id[item["id"]].choix[i] for i in item["ordre"]],
            }
            for item in attempt.questions
        ],
    }


@router.post("/tests/{attempt_id}/reponses", dependencies=[Depends(require_csrf)])
def submit_test(
    attempt_id: uuid.UUID,
    body: AnswersIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    courses: Courses = Depends(_courses),
) -> dict:
    attempt = db.get(PlacementAttempt, attempt_id)
    if attempt is None or attempt.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Test introuvable")
    if attempt.finished_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ce test est déjà terminé")
    by_id = {q.id: q for q in courses.test_banks[attempt.module]}
    expired = now > attempt.deadline
    correct = 0
    for item in attempt.questions:
        presented = body.answers.get(item["id"])
        # Réponse donnée dans l'ordre présenté : on la ramène à l'index d'origine.
        if not expired and presented is not None and 0 <= presented < len(item["ordre"]):
            correct += item["ordre"][presented] == by_id[item["id"]].reponse
    attempt.score = correct
    attempt.passed = not expired and correct >= TEST_PASS
    attempt.finished_at = now
    if attempt.passed:
        # Niveau débutant validé : les leçons du module le sont aussi (sans XP de leçon).
        for lesson in courses.module_lessons(attempt.module):
            row = db.get(LessonProgress, (user.id, lesson.id, attempt.odoo_version))
            if row is None:
                db.add(
                    LessonProgress(
                        user_id=user.id,
                        lesson_id=lesson.id,
                        odoo_version=attempt.odoo_version,
                        best_score=100,
                        validated_at=now,
                        xp_awarded=0,
                    )
                )
            elif row.validated_at is None:
                row.validated_at = now
    db.commit()
    return {
        "score": correct,
        "total": len(attempt.questions),
        "pass_mark": TEST_PASS,
        "passed": attempt.passed,
        "expired": expired,
        "retry_after_minutes": None if attempt.passed else TEST_COOLDOWN_MINUTES,
    }
