"""Académie : leçons corrigées côté serveur et tests de niveau par module."""

import random
import uuid
from datetime import datetime, timedelta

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
from app.models import LessonProgress, PlacementAttempt, User
from app.routers.labs import user_version

router = APIRouter(prefix="/academie", tags=["académie"])
_random = random.SystemRandom()


class AnswersIn(BaseModel):
    answers: dict[str, int] = Field(max_length=50)


def _courses(request: Request) -> Courses:
    return request.app.state.courses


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
                        "lab": les.lab,
                        "validated": les.id in done,
                        "best_score": progress[les.id].best_score if les.id in progress else None,
                    }
                    for les in lessons
                ],
                "module_validated": bool(lessons) and len(done) == len(lessons),
                "test": {
                    "available": module in courses.test_banks,
                    "passed": bool(last and last.passed),
                    "cooldown_until": cooldown if cooldown and cooldown > now else None,
                },
            }
        )
    return {"odoo_version": version, "modules": result}


@router.get("/lecons/{lesson_id}")
def read_lesson(lesson_id: str, _user: User = Depends(get_current_user), courses: Courses = Depends(_courses)) -> dict:
    lesson = courses.lessons.get(lesson_id)
    if lesson is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leçon introuvable")
    return {
        "id": lesson.id,
        "module": lesson.module,
        "titre": lesson.titre,
        "duree_minutes": lesson.duree_minutes,
        "xp": lesson.xp,
        "lab": lesson.lab,
        "contenu": lesson.contenu,
        # Les bonnes réponses ne sont jamais envoyées au navigateur.
        "questions": [{"id": q.id, "enonce": q.enonce, "choix": list(q.choix)} for q in lesson.questions],
    }


@router.post("/lecons/{lesson_id}/reponses", dependencies=[Depends(require_csrf)])
def answer_lesson(
    lesson_id: str,
    body: AnswersIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    courses: Courses = Depends(_courses),
) -> dict:
    lesson = courses.lessons.get(lesson_id)
    if lesson is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leçon introuvable")
    version = user_version(db, user)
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
    db.commit()
    return {"score": score, "passed": passed, "results": results, "xp_awarded": awarded, "lab": lesson.lab}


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
