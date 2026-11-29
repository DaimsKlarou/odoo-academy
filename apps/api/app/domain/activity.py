"""Règles du temps actif, de l'objectif quotidien et de la série.

Source : docs/produit/notifications-progression.md (sections 1 et 3). Fonctions pures, testées sans base.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

MIN_DAILY_GOAL_MINUTES = 30
MAX_DAILY_GOAL_MINUTES = 240

# Le navigateur envoie une pulsation toutes les 30 s d'activité réelle.
HEARTBEAT_MAX_CREDIT_SECONDS = 30
# Pulsations plus rapprochées que ce seuil (plusieurs onglets, rejeu) : rien n'est crédité.
HEARTBEAT_MIN_INTERVAL_SECONDS = 25


def heartbeat_credit(last_heartbeat_at: datetime | None, now: datetime) -> int:
    """Secondes à créditer pour une pulsation reçue à `now`."""
    if last_heartbeat_at is None:
        return HEARTBEAT_MAX_CREDIT_SECONDS
    elapsed = (now - last_heartbeat_at).total_seconds()
    if elapsed < HEARTBEAT_MIN_INTERVAL_SECONDS:
        return 0
    return int(min(HEARTBEAT_MAX_CREDIT_SECONDS, elapsed))


def local_day(now: datetime, timezone: str) -> date:
    return now.astimezone(ZoneInfo(timezone)).date()


def iso_week(day: date) -> str:
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


@dataclass
class StreakState:
    current: int
    best: int
    last_goal_day: date | None
    freeze_used_week: str | None


def _freeze_available(state: StreakState, missed_day: date) -> bool:
    return state.freeze_used_week != iso_week(missed_day)


def register_goal_met(state: StreakState, day: date) -> StreakState:
    """Met à jour la série quand l'objectif du jour `day` vient d'être atteint pour la première fois."""
    last = state.last_goal_day
    current, freeze_week = state.current, state.freeze_used_week
    if last == day:
        return state
    if last == day - timedelta(days=1):
        current += 1
    elif last == day - timedelta(days=2) and _freeze_available(state, day - timedelta(days=1)):
        # Un jour manqué : le « gel » hebdomadaire sauve la série (un seul par semaine ISO).
        current += 1
        freeze_week = iso_week(day - timedelta(days=1))
    else:
        current = 1
    return StreakState(current=current, best=max(state.best, current), last_goal_day=day, freeze_used_week=freeze_week)


def displayed_streak(state: StreakState, today: date) -> int:
    """Série affichée aujourd'hui : 0 si elle est déjà perdue, même si aucune activité ne l'a encore remise à zéro."""
    last = state.last_goal_day
    if last is None:
        return 0
    if last >= today - timedelta(days=1):
        return state.current
    if last == today - timedelta(days=2) and _freeze_available(state, today - timedelta(days=1)):
        return state.current
    return 0
