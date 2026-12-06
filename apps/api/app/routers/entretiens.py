"""Entretien d'embauche : 4 épreuves corrigées côté serveur, grade et certificat à la réussite."""

import random
import uuid
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.academie import Courses, Question
from app.db import get_db
from app.deps import get_current_user, get_now, require_csrf
from app.domain.grades import grade_for_level, next_grade
from app.entretiens import (
    EPREUVE_LABELS,
    EPREUVES,
    INTERVIEW_COOLDOWN_HOURS,
    INTERVIEW_MINUTES,
    INTERVIEW_XP,
    ORAL_MAX_CHARS,
    Interview,
    certificate_number,
    mention,
    outcome,
    score_oral,
)
from app.models import Certificate, InterviewAttempt, LabAttempt, LabSession, LessonProgress, User
from app.notifications import notify
from app.routers.labs import user_version

router = APIRouter(prefix="/entretiens", tags=["entretiens"])
_random = random.SystemRandom()


class AnswersIn(BaseModel):
    answers: dict[str, int] = Field(max_length=50)


class OralIn(BaseModel):
    reponses: dict[str, str] = Field(max_length=10)


def _interviews(request: Request) -> dict[int, Interview]:
    return request.app.state.interviews


def _courses(request: Request) -> Courses:
    return request.app.state.courses


def _module_validated(db: Session, user: User, version: str, courses: Courses, module: str) -> bool:
    lessons = courses.module_lessons(module)
    if not lessons:
        return False
    validated = db.scalar(
        select(func.count())
        .select_from(LessonProgress)
        .where(
            LessonProgress.user_id == user.id,
            LessonProgress.odoo_version == version,
            LessonProgress.lesson_id.in_([les.id for les in lessons]),
            LessonProgress.validated_at.is_not(None),
        )
    )
    return validated == len(lessons)


def _conditions(db: Session, user: User, version: str, courses: Courses, interview: Interview) -> list[dict]:
    target = grade_for_level(interview.grade)
    conditions = [
        {
            "label": f"{target.xp_required} XP" if target.xp_required else "Aucun minimum d'XP",
            "ok": user.xp >= target.xp_required,
        }
    ]
    for module in interview.modules_requis:
        conditions.append(
            {
                "label": f"Niveau débutant du module {module} validé (leçons ou test de niveau)",
                "ok": _module_validated(db, user, version, courses, module),
            }
        )
    return conditions


def _last(db: Session, user: User, grade: int, version: str) -> InterviewAttempt | None:
    return db.scalar(
        select(InterviewAttempt)
        .where(
            InterviewAttempt.user_id == user.id,
            InterviewAttempt.grade == grade,
            InterviewAttempt.odoo_version == version,
        )
        .order_by(InterviewAttempt.started_at.desc())
        .limit(1)
    )


def _cooldown_until(attempt: InterviewAttempt | None) -> datetime | None:
    if attempt and attempt.passed is False and attempt.finished_at:
        return attempt.finished_at + timedelta(hours=INTERVIEW_COOLDOWN_HOURS)
    return None


def _presented(questions: list[dict], bank: tuple[Question, ...]) -> list[dict]:
    by_id = {q.id: q for q in bank}
    return [
        {
            "id": item["id"],
            "enonce": by_id[item["id"]].enonce,
            "choix": [by_id[item["id"]].choix[i] for i in item["ordre"]],
        }
        for item in questions
    ]


def _draw(questions: tuple[Question, ...] | list[Question]) -> list[dict]:
    # L'ordre des choix est mélangé : la position ne trahit pas la bonne réponse.
    return [{"id": q.id, "ordre": _random.sample(range(len(q.choix)), len(q.choix))} for q in questions]


def _score_choices(questions: list[dict], bank: tuple[Question, ...], answers: dict[str, int]) -> tuple[int, list]:
    by_id = {q.id: q for q in bank}
    detail = []
    for item in questions:
        question = by_id[item["id"]]
        presented = answers.get(item["id"])
        correct = (
            presented is not None
            and 0 <= presented < len(item["ordre"])
            and (item["ordre"][presented] == question.reponse)
        )
        detail.append({"enonce": question.enonce, "correct": correct, "explication": question.explication})
    return round(100 * sum(d["correct"] for d in detail) / len(detail)), detail


def _report(attempt: InterviewAttempt, interview: Interview, courses: Courses) -> dict:
    scores = attempt.scores or {}
    epreuves = [
        {"code": name, "label": EPREUVE_LABELS[name], "score": scores.get(name) or 0, "passee": name in scores}
        for name in EPREUVES
    ]
    a_revoir = []
    if any(e["score"] < 70 for e in epreuves if e["code"] != "pratique"):
        for module in interview.modules_requis:
            a_revoir += [{"label": les.titre, "href": f"/academie/{les.id}"} for les in courses.module_lessons(module)]
    if (scores.get("pratique") or 0) < 70:
        a_revoir.append({"label": "Refaire le lab de l'épreuve pratique", "href": f"/labs/{interview.pratique_lab}"})
    return {
        "total": attempt.total,
        "passed": attempt.passed,
        "finished_at": attempt.finished_at,
        "epreuves": epreuves,
        "details": attempt.details or {},
        "a_revoir": [] if attempt.passed else a_revoir,
        "retry_at": _cooldown_until(attempt),
    }


def _finish(
    db: Session, attempt: InterviewAttempt, interview: Interview, user: User, now: datetime
) -> Certificate | None:
    """Clôt l'entretien : moyenne, réussite, grade, XP et certificat (une seule fois)."""
    if attempt.finished_at is not None:
        return None
    total, passed = outcome(attempt.scores or {})
    attempt.total, attempt.passed = total, passed
    attempt.finished_at = min(now, attempt.deadline)
    certificate = None
    if passed and user.grade_level == attempt.grade - 1:
        user.grade_level = attempt.grade
        user.xp += INTERVIEW_XP
        code = grade_for_level(attempt.grade).code
        year = now.year
        prefix = f"OA-{attempt.odoo_version}-{year}-{code}-"
        sequence = (
            db.scalar(select(func.count()).select_from(Certificate).where(Certificate.number.like(f"{prefix}%"))) or 0
        ) + 1
        certificate = Certificate(
            number=certificate_number(attempt.odoo_version, year, code, sequence),
            user_id=user.id,
            interview_id=attempt.id,
            grade=attempt.grade,
            odoo_version=attempt.odoo_version,
            holder_name=user.display_name,
            score=total,
            mention=mention(total),
            issued_at=now,
        )
        db.add(certificate)
        # Cloche : même transaction que le grade et le certificat, donc jamais l'un sans l'autre.
        notify(db, user.id, "grade", {"grade": attempt.grade, "titre": grade_for_level(attempt.grade).title}, now)
        notify(
            db,
            user.id,
            "certificat",
            {"numero": certificate.number, "grade": attempt.grade, "titre": grade_for_level(attempt.grade).title},
            now,
        )
    db.commit()
    return certificate


def _certificate_of(db: Session, attempt: InterviewAttempt) -> str | None:
    return db.scalar(select(Certificate.number).where(Certificate.interview_id == attempt.id))


def _state(db: Session, attempt: InterviewAttempt, interview: Interview, courses: Courses) -> dict:
    target = grade_for_level(attempt.grade)
    scores = attempt.scores or {}
    state = {
        "id": attempt.id,
        "grade": attempt.grade,
        "titre": target.title,
        "odoo_version": attempt.odoo_version,
        "deadline": attempt.deadline,
        "recruteur": interview.recruteur,
        "terminees": [name for name in EPREUVES if name in scores],
        "technique": _presented(attempt.questions["technique"], interview.technique),
        "pratique": {
            "lab": interview.pratique_lab,
            "minutes": interview.pratique_minutes,
            "started_at": attempt.practical_started_at,
            "deadline": attempt.practical_deadline,
        },
        "situation": {
            "client": interview.situation_client,
            "interlocuteur": interview.situation_interlocuteur,
            "ticket": interview.situation_ticket,
            "questions": _presented(attempt.questions["situation"], interview.situation),
        },
        "oral": [{"id": q.id, "enonce": q.enonce} for q in interview.oral],
        "oral_max_chars": ORAL_MAX_CHARS,
        "resultat": None,
    }
    if attempt.finished_at is not None:
        state["resultat"] = {**_report(attempt, interview, courses), "certificat": _certificate_of(db, attempt)}
    return state


def _own_attempt(
    db: Session, attempt_id: uuid.UUID, user: User, interviews: dict[int, Interview], now: datetime
) -> tuple[InterviewAttempt, Interview]:
    attempt = db.get(InterviewAttempt, attempt_id)
    if attempt is None or attempt.user_id != user.id or attempt.grade not in interviews:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Entretien introuvable")
    interview = interviews[attempt.grade]
    if attempt.finished_at is None and now > attempt.deadline:
        _finish(db, attempt, interview, user, now)  # temps écoulé : les épreuves non passées valent 0
    return attempt, interview


def _open_attempt(attempt: InterviewAttempt, epreuve: str) -> None:
    if attempt.finished_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cet entretien est terminé")
    if epreuve in (attempt.scores or {}):
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette épreuve a déjà été passée")


def _save_score(
    db: Session,
    attempt: InterviewAttempt,
    interview: Interview,
    user: User,
    now: datetime,
    epreuve: str,
    score: int,
    detail,
) -> None:
    # Colonnes JSON : on réaffecte un nouveau dictionnaire pour que SQLAlchemy enregistre le changement.
    attempt.scores = {**(attempt.scores or {}), epreuve: score}
    attempt.details = {**(attempt.details or {}), epreuve: detail}
    db.commit()
    if all(name in attempt.scores for name in EPREUVES):
        _finish(db, attempt, interview, user, now)


@router.get("")
def overview(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    interviews: dict[int, Interview] = Depends(_interviews),
    courses: Courses = Depends(_courses),
) -> dict:
    version = user_version(db, user)
    target = next_grade(user.grade_level)
    current = grade_for_level(user.grade_level)
    result = {
        "grade_actuel": {"level": current.level, "title": current.title},
        "cible": None,
        "odoo_version": version,
    }
    if target is None:
        return result
    interview = interviews.get(target.level)
    last = _last(db, user, target.level, version)
    cooldown = _cooldown_until(last)
    conditions = _conditions(db, user, version, courses, interview) if interview else []
    ongoing = last if last and last.finished_at is None and last.deadline > now else None
    result["cible"] = {
        "level": target.level,
        "title": target.title,
        "contenu_disponible": interview is not None,
        "recruteur": interview.recruteur if interview else None,
        "conditions": conditions,
        "conditions_ok": interview is not None and all(c["ok"] for c in conditions),
        "cooldown_until": cooldown if cooldown and cooldown > now else None,
        "en_cours": ongoing.id if ongoing else None,
        "dernier": (
            {"total": last.total, "passed": last.passed, "finished_at": last.finished_at}
            if last and last.finished_at
            else None
        ),
    }
    return result


@router.post("/{grade}", dependencies=[Depends(require_csrf)])
def start_interview(
    grade: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    interviews: dict[int, Interview] = Depends(_interviews),
    courses: Courses = Depends(_courses),
) -> dict:
    if grade != user.grade_level + 1:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cet entretien ne correspond pas à votre prochain grade")
    interview = interviews.get(grade)
    if interview is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "L'entretien de ce grade n'est pas encore disponible")
    version = user_version(db, user)
    last = _last(db, user, grade, version)
    if last and last.finished_at is None:
        if last.deadline > now:
            return _state(db, last, interview, courses)  # entretien en cours : on le reprend
        _finish(db, last, interview, user, now)
    retry_at = _cooldown_until(last)
    if retry_at and retry_at > now:
        hours = int((retry_at - now).total_seconds() // 3600) + 1
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"Nouvel entretien possible dans {hours} h.")
    if not all(c["ok"] for c in _conditions(db, user, version, courses, interview)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Les conditions d'accès à cet entretien ne sont pas remplies")
    attempt = InterviewAttempt(
        user_id=user.id,
        grade=grade,
        odoo_version=version,
        questions={
            "technique": _draw(_random.sample(list(interview.technique), interview.technique_tirage)),
            "situation": _draw(interview.situation),
        },
        scores={},
        details={},
        started_at=now,
        deadline=now + timedelta(minutes=INTERVIEW_MINUTES),
    )
    db.add(attempt)
    db.commit()
    return _state(db, attempt, interview, courses)


@router.get("/{attempt_id}")
def read_interview(
    attempt_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    interviews: dict[int, Interview] = Depends(_interviews),
    courses: Courses = Depends(_courses),
) -> dict:
    attempt, interview = _own_attempt(db, attempt_id, user, interviews, now)
    return _state(db, attempt, interview, courses)


@router.post("/{attempt_id}/epreuves/{epreuve}", dependencies=[Depends(require_csrf)])
def answer_choices(
    attempt_id: uuid.UUID,
    epreuve: Literal["technique", "situation"],
    body: AnswersIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    interviews: dict[int, Interview] = Depends(_interviews),
    courses: Courses = Depends(_courses),
) -> dict:
    attempt, interview = _own_attempt(db, attempt_id, user, interviews, now)
    _open_attempt(attempt, epreuve)
    bank = interview.technique if epreuve == "technique" else interview.situation
    score, detail = _score_choices(attempt.questions[epreuve], bank, body.answers)
    _save_score(db, attempt, interview, user, now, epreuve, score, detail)
    return _state(db, attempt, interview, courses)


@router.post("/{attempt_id}/oral", dependencies=[Depends(require_csrf)])
def answer_oral(
    attempt_id: uuid.UUID,
    body: OralIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    interviews: dict[int, Interview] = Depends(_interviews),
    courses: Courses = Depends(_courses),
) -> dict:
    attempt, interview = _own_attempt(db, attempt_id, user, interviews, now)
    _open_attempt(attempt, "oral")
    detail, scores = [], []
    for question in interview.oral:
        score, _hits = score_oral(question, body.reponses.get(question.id, ""))
        scores.append(score)
        detail.append({"enonce": question.enonce, "score": score})
    _save_score(db, attempt, interview, user, now, "oral", round(sum(scores) / len(scores)), detail)
    return _state(db, attempt, interview, courses)


@router.post("/{attempt_id}/pratique/demarrer", dependencies=[Depends(require_csrf)])
def start_practical(
    attempt_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    interviews: dict[int, Interview] = Depends(_interviews),
    courses: Courses = Depends(_courses),
) -> dict:
    attempt, interview = _own_attempt(db, attempt_id, user, interviews, now)
    _open_attempt(attempt, "pratique")
    if attempt.practical_started_at is None:
        attempt.practical_started_at = now
        attempt.practical_deadline = min(now + timedelta(minutes=interview.pratique_minutes), attempt.deadline)
        db.commit()
    return _state(db, attempt, interview, courses)


@router.post("/{attempt_id}/pratique", dependencies=[Depends(require_csrf)])
def submit_practical(
    attempt_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    interviews: dict[int, Interview] = Depends(_interviews),
    courses: Courses = Depends(_courses),
) -> dict:
    """Note l'épreuve pratique d'après les corrections du lab lancées pendant le temps imparti.

    Seule une instance démarrée après le début de l'épreuve compte : un lab déjà résolu ne sert pas.
    """
    attempt, interview = _own_attempt(db, attempt_id, user, interviews, now)
    _open_attempt(attempt, "pratique")
    if attempt.practical_started_at is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Démarrez d'abord l'épreuve pratique")
    sessions = list(
        db.scalars(
            select(LabSession).where(
                LabSession.user_id == user.id,
                LabSession.lab_id == interview.pratique_lab,
                LabSession.odoo_version == attempt.odoo_version,
                LabSession.claimed.is_(True),
                LabSession.created_at >= attempt.practical_started_at,
            )
        )
    )
    deadline = attempt.practical_deadline
    if any(s.completed_at is not None and s.completed_at <= deadline for s in sessions):
        score, detail = 100, {"resolu": True}
    else:
        attempts = (
            list(
                db.scalars(
                    select(LabAttempt).where(
                        LabAttempt.session_id.in_([s.id for s in sessions]), LabAttempt.at <= deadline
                    )
                )
            )
            if sessions
            else []
        )
        if not attempts and now <= deadline:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Aucune vérification du lab pour l'instant : lancez « Vérifier » dans le lab avant de valider.",
            )
        ratios = [sum(r["passed"] for r in a.results) / len(a.results) for a in attempts if a.results]
        score, detail = round(100 * max(ratios, default=0)), {"resolu": False}
    _save_score(db, attempt, interview, user, now, "pratique", score, detail)
    return _state(db, attempt, interview, courses)


@router.post("/{attempt_id}/terminer", dependencies=[Depends(require_csrf)])
def finish_interview(
    attempt_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    interviews: dict[int, Interview] = Depends(_interviews),
    courses: Courses = Depends(_courses),
) -> dict:
    """Termine l'entretien maintenant : les épreuves non passées valent 0."""
    attempt, interview = _own_attempt(db, attempt_id, user, interviews, now)
    _finish(db, attempt, interview, user, now)
    return _state(db, attempt, interview, courses)
