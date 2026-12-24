"""Fiches de révision, entraînement libre, vitrine (médailles, trophées, certificats) et classement."""

import random
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from typing import Literal

import yaml
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.academie import Courses, Question
from app.db import get_db
from app.deps import get_current_user, get_now
from app.domain.cibles import cible_max
from app.domain.grades import grade_for_level
from app.models import AdventureProgress, Certificate, LabSession, LessonProgress, User
from app.routers.labs import user_version

router = APIRouter(tags=["carrière"])
_random = random.SystemRandom()
TRAINING_SIZE = 10
METALS = ("bronze", "argent", "or")
MEDAL_POINTS = {"bronze": 100, "argent": 150, "or": 200}


def load_fiches(content_dir: Path) -> list[dict]:
    fiches = []
    for path in sorted((content_dir / "fiches").glob("grade-*.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        fiches.append({"grade": int(raw["grade"]), "titre": raw["titre"], "contenu": raw["contenu"]})
    return fiches


def _courses(request: Request) -> Courses:
    return request.app.state.courses


@router.get("/fiches")
def fiches(request: Request, user: User = Depends(get_current_user)) -> list[dict]:
    # Fiches des grades obtenus et du prochain grade (celui de l'entretien à préparer).
    return [{**f, "ouverte": f["grade"] <= user.grade_level + 1} for f in request.app.state.fiches]


def _training_bank(courses: Courses, cible: int) -> dict[str, tuple[str, Question]]:
    """Questions des leçons et des tests de niveau à la portée de la cible, avec identifiant unique et module."""
    bank: dict[str, tuple[str, Question]] = {}
    for lesson in courses.lessons.values():
        for q in lesson.questions:
            bank[f"{lesson.id}:{q.id}"] = (lesson.module, q)
    for module, questions in courses.test_banks.items():
        for q in questions:
            bank[f"test-{module}:{q.id}"] = (module, q)
    return {key: (module, q) for key, (module, q) in bank.items() if q.cible <= cible}


@router.get("/entrainement")
def training(
    module: str | None = None, user: User = Depends(get_current_user), courses: Courses = Depends(_courses)
) -> dict:
    """Série de 10 questions au hasard, sans XP : s'entraîner sans enjeu (les réponses restent sur le serveur)."""
    bank = _training_bank(courses, cible_max(user))
    modules = sorted({m for m, _q in bank.values()})
    keys = [k for k, (m, _q) in bank.items() if module is None or m == module]
    drawn = _random.sample(keys, min(TRAINING_SIZE, len(keys)))
    return {
        "modules": modules,
        "questions": [{"id": k, "enonce": bank[k][1].enonce, "choix": list(bank[k][1].choix)} for k in drawn],
    }


class TrainingIn(BaseModel):
    answers: dict[str, int] = Field(max_length=TRAINING_SIZE)


@router.post("/entrainement/corriger")
def correct_training(
    body: TrainingIn, user: User = Depends(get_current_user), courses: Courses = Depends(_courses)
) -> dict:
    bank = _training_bank(courses, cible_max(user))
    results = []
    for key, answer in body.answers.items():
        if key in bank:
            q = bank[key][1]
            results.append(
                {"id": key, "correct": answer == q.reponse, "bonne_reponse": q.reponse, "explication": q.explication}
            )
    score = round(100 * sum(r["correct"] for r in results) / len(results)) if results else 0
    return {"score": score, "results": results}


def _metal(session: LabSession, sla_minutes: int) -> str:
    """Or dans le SLA, argent dans deux fois le SLA, bronze au-delà."""
    elapsed = session.completed_at - session.created_at
    if elapsed <= timedelta(minutes=sla_minutes):
        return "or"
    return "argent" if elapsed <= timedelta(minutes=2 * sla_minutes) else "bronze"


def showcase_of(db: Session, user: User, catalog: dict, courses: Courses) -> dict:
    medals: dict[tuple[str, str], dict] = {}
    for session in db.scalars(
        select(LabSession)
        .where(LabSession.user_id == user.id, LabSession.completed_at.is_not(None))
        .order_by(LabSession.completed_at)
    ):
        lab = catalog.get(session.lab_id)
        if lab is None:
            continue
        metal = _metal(session, lab.ticket.sla_minutes)
        key = (session.lab_id, session.odoo_version)
        best = medals.get(key)
        if best is None or METALS.index(metal) > METALS.index(best["metal"]):
            medals[key] = {"lab": lab.id, "titre": lab.titre, "odoo_version": session.odoo_version, "metal": metal}
    certificates = [
        {"numero": c.number, "grade_titre": grade_for_level(c.grade).title, "mention": c.mention}
        for c in db.scalars(select(Certificate).where(Certificate.user_id == user.id).order_by(Certificate.grade))
    ]
    validated = {
        row.lesson_id
        for row in db.scalars(
            select(LessonProgress).where(LessonProgress.user_id == user.id, LessonProgress.validated_at.is_not(None))
        )
    }
    modules_done = sorted(
        m
        for m in {les.module for les in courses.lessons.values()}
        if (lessons := courses.module_lessons(m, cible_max(user))) and all(les.id in validated for les in lessons)
    )
    trophies = [
        ("premier-lab", "Premier ticket résolu", bool(medals)),
        ("module", "Premier module validé", bool(modules_done)),
        ("serie-7", "7 jours de série", user.streak_best >= 7),
        ("serie-30", "30 jours de série", user.streak_best >= 30),
        ("certificat", "Premier certificat de grade", bool(certificates)),
        ("or-3", "3 médailles d'or", sum(m["metal"] == "or" for m in medals.values()) >= 3),
    ]
    return {
        "medailles": list(medals.values()),
        "trophees": [{"code": c, "label": label, "obtenu": ok} for c, label, ok in trophies],
        "certificats": certificates,
        "modules_valides": modules_done,
        "lecons_validees": len(validated),
    }


def points(showcase: dict, user: User) -> int:
    """Points du classement : leçons, modules, tickets (selon la médaille), entretiens réussis."""
    return (
        10 * showcase["lecons_validees"]
        + 100 * len(showcase["modules_valides"])
        + sum(MEDAL_POINTS[m["metal"]] for m in showcase["medailles"])
        + 500 * user.grade_level
    )


@router.get("/vitrine")
def showcase(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    courses: Courses = Depends(_courses),
) -> dict:
    data = showcase_of(db, user, request.app.state.lab_catalog, courses)
    return {**data, "points": points(data, user)}


def week_points(db: Session, user: User, catalog: dict, since: datetime) -> int:
    """Points gagnés depuis `since` (début de la semaine) : leçons, tickets résolus, certificats."""
    lessons = (
        db.scalar(
            select(func.count())
            .select_from(LessonProgress)
            .where(LessonProgress.user_id == user.id, LessonProgress.validated_at >= since)
        )
        or 0
    )
    best: dict[str, str] = {}
    for session in db.scalars(
        select(LabSession).where(LabSession.user_id == user.id, LabSession.completed_at >= since)
    ):
        lab = catalog.get(session.lab_id)
        if lab is None:
            continue
        metal = _metal(session, lab.ticket.sla_minutes)
        if session.lab_id not in best or METALS.index(metal) > METALS.index(best[session.lab_id]):
            best[session.lab_id] = metal
    certificates = (
        db.scalar(
            select(func.count())
            .select_from(Certificate)
            .where(Certificate.user_id == user.id, Certificate.issued_at >= since)
        )
        or 0
    )
    return 10 * lessons + sum(MEDAL_POINTS[m] for m in best.values()) + 500 * certificates


def week_start(now: datetime) -> datetime:
    """Lundi 0 h (UTC, fuseau d'Abidjan) de la semaine en cours : les ligues repartent de zéro chaque lundi."""
    monday = (now - timedelta(days=now.weekday())).date()
    return datetime.combine(monday, time.min, tzinfo=UTC)


def _mountain_board(db: Session, user: User) -> dict:
    """Classement de la montagne d'aventure : total des meilleurs scores de défis, pseudo et points seulement."""
    version = user_version(db, user)
    totals = dict(
        db.execute(
            select(AdventureProgress.user_id, func.sum(AdventureProgress.best_score))
            .where(AdventureProgress.odoo_version == version)
            .group_by(AdventureProgress.user_id)
        ).all()
    )
    players = db.scalars(select(User).where(User.leaderboard_opt_in.is_(True), User.pseudo.is_not(None)))
    rows = [
        {"pseudo": p.pseudo, "points": int(totals.get(p.id, 0) or 0), "moi": p.id == user.id}
        for p in players
        if totals.get(p.id)
    ]
    rows.sort(key=lambda r: -r["points"])
    for rank, row in enumerate(rows, 1):
        row["rang"] = rank
    return {
        "ligue": f"Montagne d'aventure · Odoo {version}",
        "periode": "total",
        "vue": "montagne",
        "lignes": rows[:50],
        "participe": bool(user.leaderboard_opt_in and user.pseudo),
    }


@router.get("/classement")
def leaderboard(
    request: Request,
    periode: Literal["semaine", "total"] = "semaine",
    vue: Literal["ligue", "montagne"] = "ligue",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    courses: Courses = Depends(_courses),
) -> dict:
    """Ligue du grade de l'apprenant : seuls le pseudo et les points sont visibles (jamais nom ni e-mail)."""
    if vue == "montagne":
        return _mountain_board(db, user)
    catalog = request.app.state.lab_catalog
    players = db.scalars(
        select(User).where(
            User.leaderboard_opt_in.is_(True), User.pseudo.is_not(None), User.grade_level == user.grade_level
        )
    )
    since = week_start(now)
    rows = [
        {
            "pseudo": p.pseudo,
            "points": (
                week_points(db, p, catalog, since)
                if periode == "semaine"
                else points(showcase_of(db, p, catalog, courses), p)
            ),
            "moi": p.id == user.id,
        }
        for p in players
    ]
    rows.sort(key=lambda r: -r["points"])
    for rank, row in enumerate(rows, 1):
        row["rang"] = rank
    return {
        "ligue": grade_for_level(user.grade_level).title,
        "periode": periode,
        "depuis": since,
        "lignes": rows[:50],
        "participe": bool(user.leaderboard_opt_in and user.pseudo),
    }
