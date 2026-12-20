"""Schémas d'entrée et de sortie. Entrées strictes : tout champ inconnu est refusé (règle 7)."""

import uuid
from datetime import date, datetime
from typing import Literal
from zoneinfo import available_timezones

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.domain.activity import MAX_DAILY_GOAL_MINUTES, MIN_DAILY_GOAL_MINUTES
from app.models import Role

_TIMEZONES = available_timezones()


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RegisterIn(StrictModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    display_name: str = Field(min_length=2, max_length=80)


class LoginIn(StrictModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class PreferencesIn(StrictModel):
    daily_goal_minutes: int | None = Field(default=None, ge=MIN_DAILY_GOAL_MINUTES, le=MAX_DAILY_GOAL_MINUTES)
    timezone: str | None = None
    theme: Literal["system", "light", "dark"] | None = None
    reminder_hour: int | None = Field(default=None, ge=-1, le=23)  # -1 : pas de rappel
    reduced_motion: bool | None = None
    pseudo: str | None = Field(default=None, min_length=3, max_length=24, pattern=r"^[A-Za-z0-9_.-]+$")
    leaderboard_opt_in: bool | None = None
    bio: str | None = Field(default=None, max_length=280)
    accepts_connections: bool | None = None
    message_email: bool | None = None
    lab_lang: Literal["fr_FR", "en_US"] | None = None

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str | None) -> str | None:
        if value is not None and value not in _TIMEZONES:
            raise ValueError("Fuseau horaire inconnu")
        return value


class RoleIn(StrictModel):
    role: Role


class HeartbeatIn(StrictModel):
    source: Literal["lecon", "lab", "editeur", "terminal", "revision", "entrainement"]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str
    role: str
    timezone: str
    daily_goal_minutes: int
    grade_level: int = 0
    xp: int = 0
    pseudo: str | None = None
    leaderboard_opt_in: bool = False
    theme: str = "system"
    reminder_hour: int | None = None
    reduced_motion: bool = False
    avatar_version: int = 0  # 0 = pas de photo ; sinon à passer en paramètre de /me/avatar pour le cache
    bio: str | None = None
    accepts_connections: bool = True
    message_email: bool = True
    lab_lang: str = "fr_FR"


class NotificationOut(BaseModel):
    id: int
    kind: str
    payload: dict
    created_at: datetime
    read: bool


class NotificationsOut(BaseModel):
    unread: int
    items: list[NotificationOut]


class SessionOut(BaseModel):
    user: UserOut
    csrf_token: str


class CsrfOut(BaseModel):
    csrf_token: str


class GradeOut(BaseModel):
    level: int
    title: str
    xp_required: int


class TodayOut(BaseModel):
    day: date
    active_seconds: int
    goal_seconds: int
    goal_met: bool


class StreakOut(BaseModel):
    current: int
    best: int


class ProgressionOut(BaseModel):
    xp: int
    grade: GradeOut
    next_grade: GradeOut | None
    xp_to_next_grade: int | None
    xp_condition_met: bool
    today: TodayOut
    streak: StreakOut


class HeartbeatOut(BaseModel):
    credited_seconds: int
    today: TodayOut
    streak: StreakOut


class ActivityDayOut(BaseModel):
    day: date
    active_seconds: int
    goal_met: bool
