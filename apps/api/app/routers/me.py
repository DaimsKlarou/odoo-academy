"""Profil de l'apprenant, préférences, progression et temps actif."""

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, get_now, require_csrf
from app.domain import activity as act
from app.domain.grades import grade_for_level, next_grade, xp_condition_met
from app.models import DailyActivity, User
from app.schemas import (
    ActivityDayOut,
    GradeOut,
    HeartbeatIn,
    HeartbeatOut,
    PreferencesIn,
    ProgressionOut,
    StreakOut,
    TodayOut,
    UserOut,
)

router = APIRouter(tags=["apprenant"])


def _goal_seconds(user: User) -> int:
    return max(act.MIN_DAILY_GOAL_MINUTES, user.daily_goal_minutes) * 60


def _streak_state(user: User) -> act.StreakState:
    return act.StreakState(user.streak_current, user.streak_best, user.last_goal_day, user.freeze_used_week)


def _streak_out(user: User, now: datetime) -> StreakOut:
    today = act.local_day(now, user.timezone)
    return StreakOut(current=act.displayed_streak(_streak_state(user), today), best=user.streak_best)


def _today(db: Session, user: User, now: datetime) -> TodayOut:
    day = act.local_day(now, user.timezone)
    row = db.get(DailyActivity, (user.id, day))
    active = row.active_seconds if row else 0
    goal = _goal_seconds(user)
    return TodayOut(day=day, active_seconds=active, goal_seconds=goal, goal_met=active >= goal)


@router.get("/me", response_model=UserOut)
def read_me(user: User = Depends(get_current_user)) -> User:
    return user


@router.patch("/me/preferences", response_model=UserOut, dependencies=[Depends(require_csrf)])
def update_preferences(
    body: PreferencesIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    if body.daily_goal_minutes is not None:
        user.daily_goal_minutes = body.daily_goal_minutes
    if body.timezone is not None:
        user.timezone = body.timezone
    for field in ("theme", "reduced_motion", "leaderboard_opt_in", "accepts_connections", "message_email", "lab_lang"):
        if getattr(body, field) is not None:
            setattr(user, field, getattr(body, field))
    if body.bio is not None:
        user.bio = body.bio.strip() or None  # chaîne vide : effacer la bio
    if body.reminder_hour is not None:
        user.reminder_hour = None if body.reminder_hour < 0 else body.reminder_hour
    if body.pseudo is not None and body.pseudo != user.pseudo:
        taken = db.scalar(select(User.id).where(func.lower(User.pseudo) == body.pseudo.lower(), User.id != user.id))
        if taken:
            raise HTTPException(status.HTTP_409_CONFLICT, "Ce pseudo est déjà pris")
        user.pseudo = body.pseudo
    db.commit()
    return user


@router.get("/me/progression", response_model=ProgressionOut)
def read_progression(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> ProgressionOut:
    current, target = grade_for_level(user.grade_level), next_grade(user.grade_level)
    return ProgressionOut(
        xp=user.xp,
        grade=GradeOut(**current.__dict__),
        next_grade=GradeOut(**target.__dict__) if target else None,
        xp_to_next_grade=max(0, target.xp_required - user.xp) if target else None,
        xp_condition_met=xp_condition_met(user.xp, user.grade_level),
        today=_today(db, user, now),
        streak=_streak_out(user, now),
    )


@router.post("/activity/heartbeat", response_model=HeartbeatOut, dependencies=[Depends(require_csrf)])
def heartbeat(
    body: HeartbeatIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> HeartbeatOut:
    """Pulsation envoyée par le navigateur toutes les 30 s d'activité réelle (règle N4)."""
    # Verrou sur la ligne de l'utilisateur : deux onglets simultanés ne peuvent pas être crédités deux fois.
    locked = db.scalar(select(User).where(User.id == user.id).with_for_update())
    credited = act.heartbeat_credit(locked.last_heartbeat_at, now)
    day = act.local_day(now, locked.timezone)

    if credited:
        locked.last_heartbeat_at = now
        row = db.get(DailyActivity, (locked.id, day))
        if row is None:
            row = DailyActivity(user_id=locked.id, day=day, active_seconds=0, goal_seconds=_goal_seconds(locked))
            db.add(row)
        row.active_seconds += credited
        row.goal_seconds = _goal_seconds(locked)
        if not row.goal_met and row.active_seconds >= row.goal_seconds:
            row.goal_met = True
            state = act.register_goal_met(_streak_state(locked), day)
            locked.streak_current, locked.streak_best = state.current, state.best
            locked.last_goal_day, locked.freeze_used_week = state.last_goal_day, state.freeze_used_week
        db.commit()

    return HeartbeatOut(credited_seconds=credited, today=_today(db, locked, now), streak=_streak_out(locked, now))


@router.get("/me/activity", response_model=list[ActivityDayOut])
def read_activity(
    days: int = Query(default=30, ge=1, le=366),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> list[DailyActivity]:
    since = act.local_day(now, user.timezone) - timedelta(days=days - 1)
    query = (
        select(DailyActivity)
        .where(DailyActivity.user_id == user.id, DailyActivity.day >= since)
        .order_by(DailyActivity.day)
    )
    return list(db.scalars(query))
