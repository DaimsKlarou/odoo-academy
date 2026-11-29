"""Mode Aventure en labs sur mesure : score selon problèmes et temps, énoncé de moins en moins détaillé, villes."""

from datetime import timedelta

import pytest

from app import aventure
from app.labs import service
from app.labs.catalog import load_adventure_labs
from app.labs.grading import CheckResult
from app.models import AdventureProgress, LabSession
from tests.conftest import login
from tests.test_labs import REPO_CONTENT

LABS = load_adventure_labs(REPO_CONTENT)
V01 = LABS["v01-m01"]


def _results(*passed, guards_ok=True):
    items = [CheckResult(f"pb-{i}", f"Libellé {i}", ok, "Détail qui aide") for i, ok in enumerate(passed, 1)]
    items.append(CheckResult("garde-x", "Rien de cassé", guards_ok, "Vous avez supprimé des données"))
    return items


def test_time_factor_decreases_then_stops_at_the_floor():
    assert aventure.time_factor(10 * 60, 25) == 1.0
    assert aventure.time_factor(25 * 60, 25) == 1.0
    assert 0.4 < aventure.time_factor(40 * 60, 25) < 1.0
    assert aventure.time_factor(75 * 60, 25) == pytest.approx(0.4)
    assert aventure.time_factor(10_000 * 60, 25) == 0.4


def test_score_depends_on_problems_fixed_time_hints_and_damage():
    full = aventure.compute_score(100, 2, 2, 0, 25, 0, False)
    assert full == 100
    assert aventure.compute_score(100, 1, 2, 0, 25, 0, False) == 50  # moitié des problèmes
    assert aventure.compute_score(100, 2, 2, 75 * 60, 25, 0, False) == 40  # trop lent : plancher 40 %
    assert aventure.compute_score(100, 2, 2, 0, 25, 2, False) == 84  # deux indices : -16
    assert aventure.compute_score(100, 2, 2, 0, 25, 0, True) == 70  # corrections destructrices
    assert aventure.compute_score(100, 0, 2, 0, 25, 0, False) == 0


def test_statement_gets_vaguer_as_detail_rises():
    results = _results(True, False)
    easy = aventure.present_results(1, results)
    hard = aventure.present_results(3, results)
    assert easy[0].label == "Libellé 1" and easy[1].detail == "Détail qui aide"
    assert [r.label for r in hard] == ["Problème 1", "Problème 2"] and all(r.detail == "" for r in hard)
    assert len(aventure.present_results(3, _results(True, True))) == 2  # la protection reste invisible si tout va bien
    assert aventure.present_results(3, _results(True, True, guards_ok=False))[-1].code == "garde-x"


def test_catalog_has_the_reference_challenge():
    assert V01.kind == "aventure" and V01.seed_mode == "rpc" and V01.aventure.problemes == 2
    assert V01.objectifs == () and "sale_management" in V01.odoo_modules
    # La base saine est partagée : son nom ne dépend pas du défi, seulement du profil et des modules.
    assert V01.template_name("19").startswith("tpl_base_")


def _session(db, user, clock, lab):
    session = LabSession(
        user_id=user.id, lab_id=lab.id, odoo_version="19", status="running", claimed=True,
        name="lab_00000000aa", created_at=clock.now, expires_at=clock.now + timedelta(hours=3),
        last_activity_at=clock.now,
    )  # fmt: skip
    db.add(session)
    db.commit()
    return session


def test_scoring_keeps_the_best_and_only_pays_the_improvement(make_user, db, clock):
    user = make_user()
    session = _session(db, user, clock, V01)
    clock.advance(minutes=10)
    passed, shown, xp = service._score_adventure(db, V01, session, user, _results(True, False), clock.now)
    assert passed is False and xp == 50 and user.xp == 50
    # Un second essai moins bon ne rapporte rien et ne baisse pas le record.
    clock.advance(minutes=5)
    _, _, xp = service._score_adventure(db, V01, session, user, _results(False, False), clock.now)
    assert xp == 0
    clock.advance(minutes=5)
    passed, _, xp = service._score_adventure(db, V01, session, user, _results(True, True), clock.now)
    assert passed is True and xp == 50 and user.xp == 100  # 100 points moins les 50 déjà accordés
    row = db.get(AdventureProgress, (user.id, "v01-m01", "19"))
    assert row.best_score == 100 and row.best_fixed == 2 and row.solved_at is not None and row.attempts == 3
    assert session.completed_at is not None


def test_slow_or_destructive_runs_score_lower(make_user, db, clock):
    user = make_user()
    session = _session(db, user, clock, V01)
    clock.advance(minutes=200)
    _, _, _ = service._score_adventure(db, V01, session, user, _results(True, True, guards_ok=False), clock.now)
    row = db.get(AdventureProgress, (user.id, "v01-m01", "19"))
    assert row.best_score == round(100 * 0.4 * 0.7)  # plancher de temps et corrections destructrices


def test_challenges_stay_out_of_the_lab_list_and_a_locked_town_is_closed(client, make_user, app):
    make_user()
    csrf = login(client)
    assert "v01-m01" not in [lab["id"] for lab in client.get("/labs").json()]
    one = client.get("/labs/v01-m01").json()
    assert one["kind"] == "aventure" and one["aventure"]["detail"] == 1 and one["objectifs"] == []
    mountain = client.get("/aventure").json()
    assert mountain["villes"][0]["debloquee"] is True
    assert any(d["code"] == "v01-m01" for d in mountain["villes"][0]["defis"])
    # Une ville dont le seuil n'est pas atteint refuse le démarrage.
    app.state.towns[1] = aventure.Town(1, "Val-des-Brumes", "350 m", 500, "")
    assert client.post("/labs/v01-m01/sessions", headers={"X-CSRF-Token": csrf}).status_code == 403


def test_hints_are_bought_one_by_one(client, make_user, db):
    user = make_user()
    csrf = login(client)
    first = client.post("/aventure/defis/v01-m01/indice", headers={"X-CSRF-Token": csrf}).json()
    assert len(first["indices"]) == 1 and first["nb_indices"] == 3
    client.post("/aventure/defis/v01-m01/indice", headers={"X-CSRF-Token": csrf})
    assert len(client.get("/aventure/defis/v01-m01").json()["indices"]) == 2
    assert db.get(AdventureProgress, (user.id, "v01-m01", "19")).hints_used == 2
    assert client.get("/aventure/defis/v01-m01").json()["explication"] is None  # révélée une fois résolu


def test_mountain_leaderboard_ranks_total_best_scores(client, make_user, db, clock):
    user = make_user(pseudo="awa", leaderboard_opt_in=True)
    rival = make_user(email="rival@academy-demo.ci", pseudo="rival", leaderboard_opt_in=True)
    make_user(email="discret@academy-demo.ci", pseudo="discret")  # sans participation : invisible
    db.add_all(
        [
            AdventureProgress(user_id=user.id, code="v01-m01", odoo_version="19", best_score=70, best_fixed=1),
            AdventureProgress(user_id=rival.id, code="v01-m01", odoo_version="19", best_score=90, best_fixed=2),
        ]
    )
    db.commit()
    login(client)
    board = client.get("/classement?vue=montagne").json()
    assert [(r["pseudo"], r["points"], r["rang"]) for r in board["lignes"]] == [("rival", 90, 1), ("awa", 70, 2)]
    assert "email" not in str(board)


def test_ten_challenges_climb_in_difficulty():
    assert sorted(LABS) == [f"v{n:02d}-m01" for n in range(1, 11)]
    ordered = [LABS[k].aventure for k in sorted(LABS)]
    assert [a.ville for a in ordered] == list(range(1, 11))
    assert [a.points for a in ordered] == [100 + 10 * i for i in range(10)]
    assert [a.detail for a in ordered] == sorted(a.detail for a in ordered)  # de moins en moins détaillé
    assert ordered[0].detail == 1 and ordered[-1].detail == 4
    assert ordered[-1].problemes >= 6 and ordered[-1].temps_reference_minutes >= 60
    assert ordered[0].problemes < ordered[-1].problemes
    for lab in LABS.values():
        assert lab.seed_mode == "rpc" and lab.aventure.problemes >= 2 and len(lab.aventure.indices) >= 2
