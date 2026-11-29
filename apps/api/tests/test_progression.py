"""Temps actif, objectif quotidien, série et grades (docs/produit/notifications-progression.md)."""

from datetime import UTC, date, datetime, timedelta

from app.domain import activity as act
from app.domain.grades import next_grade, xp_condition_met
from tests.conftest import login

# --- Règles pures -------------------------------------------------------------------------------------------


def test_heartbeat_credit_rules():
    now = datetime(2026, 11, 30, 10, 0, tzinfo=UTC)
    assert act.heartbeat_credit(None, now) == 30
    assert act.heartbeat_credit(now - timedelta(seconds=10), now) == 0  # autre onglet : rien
    assert act.heartbeat_credit(now - timedelta(seconds=28), now) == 28
    assert act.heartbeat_credit(now - timedelta(minutes=10), now) == 30  # jamais plus de 30 s


def test_streak_grows_freezes_once_a_week_then_resets():
    state = act.StreakState(current=0, best=0, last_goal_day=None, freeze_used_week=None)
    monday = date(2026, 11, 30)
    state = act.register_goal_met(state, monday)
    state = act.register_goal_met(state, monday + timedelta(days=1))
    assert state.current == 2
    # Mercredi manqué : le gel de la semaine sauve la série jeudi.
    state = act.register_goal_met(state, monday + timedelta(days=3))
    assert state.current == 3
    # Vendredi manqué, même semaine : plus de gel, la série repart à 1 samedi.
    state = act.register_goal_met(state, monday + timedelta(days=5))
    assert state.current == 1
    assert state.best == 3


def test_displayed_streak_drops_to_zero_when_lost():
    state = act.StreakState(current=5, best=5, last_goal_day=date(2026, 11, 30), freeze_used_week=None)
    assert act.displayed_streak(state, date(2026, 12, 1)) == 5
    assert act.displayed_streak(state, date(2026, 12, 2)) == 5  # encore rattrapable grâce au gel
    assert act.displayed_streak(state, date(2026, 12, 3)) == 0


def test_grade_thresholds():
    assert next_grade(0).title == "Stagiaire Odoo"
    assert next_grade(7) is None
    assert not xp_condition_met(1_499, 1)
    assert xp_condition_met(1_500, 1)


# --- Parcours par l'API --------------------------------------------------------------------------------------


def _work(client, clock, csrf, minutes: int) -> tuple[dict, str]:
    """Simule `minutes` de travail actif : une pulsation toutes les 30 s.

    Comme le fera le front, la session est rafraîchie quand le jeton d'accès (15 min) expire.
    Renvoie la dernière réponse et le jeton CSRF courant.
    """
    body = {}
    for _ in range(minutes * 2):
        clock.advance(seconds=30)
        response = client.post("/activity/heartbeat", json={"source": "lab"}, headers={"X-CSRF-Token": csrf})
        if response.status_code == 401:
            csrf = client.post("/auth/refresh", headers={"X-CSRF-Token": csrf}).json()["csrf_token"]
            response = client.post("/activity/heartbeat", json={"source": "lab"}, headers={"X-CSRF-Token": csrf})
        assert response.status_code == 200, response.text
        body = response.json()
    return body, csrf


def test_thirty_minutes_reach_the_daily_goal_and_start_a_streak(client, make_user, clock):
    make_user()
    csrf = login(client)
    body, _ = _work(client, clock, csrf, 30)
    assert body["today"]["active_seconds"] == 1800
    assert body["today"]["goal_met"] is True
    assert body["streak"]["current"] == 1

    progression = client.get("/me/progression").json()
    assert progression["today"]["goal_met"] is True
    assert progression["grade"]["title"] == "Étudiant"
    assert progression["next_grade"]["title"] == "Stagiaire Odoo"


def test_several_tabs_do_not_inflate_active_time(client, make_user, clock):
    make_user()
    csrf = login(client)
    for _ in range(20):  # 4 onglets envoient chacun une pulsation toutes les 30 s pendant 5 min
        clock.advance(seconds=30)
        for _ in range(4):
            client.post("/activity/heartbeat", json={"source": "lecon"}, headers={"X-CSRF-Token": csrf})
    assert client.get("/me/progression").json()["today"]["active_seconds"] == 600


def test_streak_continues_the_next_day(client, make_user, clock):
    make_user()
    csrf = login(client)
    _, csrf = _work(client, clock, csrf, 30)
    clock.advance(days=1)
    body, _ = _work(client, clock, csrf, 30)
    assert body["streak"]["current"] == 2
    history = client.get("/me/activity?days=7").json()
    assert [d["goal_met"] for d in history] == [True, True]


def test_daily_goal_cannot_go_below_thirty_minutes(client, make_user):
    make_user()
    csrf = login(client)
    headers = {"X-CSRF-Token": csrf}
    assert client.patch("/me/preferences", json={"daily_goal_minutes": 20}, headers=headers).status_code == 422
    ok = client.patch("/me/preferences", json={"daily_goal_minutes": 45, "timezone": "Europe/Paris"}, headers=headers)
    assert ok.status_code == 200
    assert ok.json()["daily_goal_minutes"] == 45
    assert client.patch("/me/preferences", json={"timezone": "Mars/Olympus"}, headers=headers).status_code == 422
