"""Mode Aventure en labs sur mesure : score selon problèmes et temps, énoncé de moins en moins détaillé, étapes."""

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
V01 = LABS["v01-m02"]  # étude de cas complète de l'étape 1 (Dépôt Forum, Adjamé)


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
    assert V01.kind == "aventure" and V01.seed_mode == "rpc" and V01.aventure.problemes == 3
    assert V01.objectifs == () and {"sale_management", "base_automation"} <= set(V01.odoo_modules)
    # Le correcteur vérifie avec les droits réels des commerciaux et du responsable, pas seulement en administrateur.
    assert V01.api_key_users == ("k.traore", "a.yao", "m.kone")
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
    passed, shown, xp = service._score_adventure(db, V01, session, user, _results(True, False, False), clock.now)
    assert passed is False and xp == 33 and user.xp == 33  # un problème sur trois
    # Un second essai moins bon ne rapporte rien et ne baisse pas le record.
    clock.advance(minutes=5)
    _, _, xp = service._score_adventure(db, V01, session, user, _results(False, False, False), clock.now)
    assert xp == 0
    clock.advance(minutes=5)
    passed, _, xp = service._score_adventure(db, V01, session, user, _results(True, True, True), clock.now)
    assert passed is True and xp == 67 and user.xp == 100  # 100 points moins les 33 déjà accordés
    row = db.get(AdventureProgress, (user.id, "v01-m02", "19"))
    assert row.best_score == 100 and row.best_fixed == 3 and row.solved_at is not None and row.attempts == 3
    assert session.completed_at is not None


def test_slow_or_destructive_runs_score_lower(make_user, db, clock):
    user = make_user()
    session = _session(db, user, clock, V01)
    clock.advance(minutes=200)
    _, _, _ = service._score_adventure(db, V01, session, user, _results(True, True, True, guards_ok=False), clock.now)
    row = db.get(AdventureProgress, (user.id, "v01-m02", "19"))
    assert row.best_score == round(100 * 0.4 * 0.7)  # plancher de temps et corrections destructrices


def test_challenges_stay_out_of_the_lab_list_and_only_the_first_stage_is_open(client, make_user):
    make_user()
    csrf = login(client)
    assert "v01-m02" not in [lab["id"] for lab in client.get("/labs").json()]
    one = client.get("/labs/v01-m02").json()
    assert one["kind"] == "aventure" and one["aventure"]["detail"] == 1 and one["objectifs"] == []
    stages = client.get("/aventure").json()["etapes"]
    assert [s["statut"] for s in stages] == ["active"] + ["verrouillee"] * 9
    first = stages[0]
    assert first["entreprise"] == "Dépôt Forum" and first["quartier"] == "Adjamé"
    assert first["coordonnees"] == [-4.0244, 5.3536] and first["altitude"] == 10
    # L'étude de cas est décrite dans la fenêtre de l'incident ; tant qu'elle n'est pas prête, un défi d'entraînement.
    assert len(first["problematiques"]) == 3 and first["attendu"] and first["livrable"] and first["contexte"]
    assert first["etude_prete"] is True and first["defis"][0]["etude"] is True
    assert stages[1]["etude_prete"] is False and stages[1]["defis"][0]["etude"] is False
    assert [d["code"] for d in first["defis"]] == ["v01-m02"]
    # Une étape verrouillée refuse le démarrage du lab et les indices.
    assert client.post("/labs/v02-m01/sessions", headers={"X-CSRF-Token": csrf}).status_code == 403
    assert client.post("/aventure/defis/v02-m01/indice", headers={"X-CSRF-Token": csrf}).status_code == 403


def test_points_alone_do_not_open_the_next_stage_only_a_validated_challenge_does(client, make_user, db, clock):
    user = make_user()
    csrf = login(client)
    # Un très bon score partiel (un problème sur deux corrigé) ne suffit pas : le correcteur n'a pas tout validé.
    row = AdventureProgress(user_id=user.id, code="v01-m02", odoo_version="19", best_score=900, best_fixed=1)
    db.add(row)
    db.commit()
    assert client.post("/aventure/defis/v02-m01/indice", headers={"X-CSRF-Token": csrf}).status_code == 403
    assert [s["statut"] for s in client.get("/aventure").json()["etapes"]][:2] == ["active", "verrouillee"]

    row.solved_at = clock.now  # posé par labs/service.py quand tous les tests du défi passent
    db.commit()
    stages = client.get("/aventure").json()["etapes"]
    assert [s["statut"] for s in stages][:3] == ["terminee", "active", "verrouillee"]
    assert client.post("/aventure/defis/v02-m01/indice", headers={"X-CSRF-Token": csrf}).status_code == 200
    assert client.post("/labs/v03-m01/sessions", headers={"X-CSRF-Token": csrf}).status_code == 403


def test_stages_must_stay_in_abidjan_and_climb(tmp_path):
    folder = tmp_path / "aventure"
    folder.mkdir()
    line = '  - {{id: {id}, entreprise: "E", quartier: "Q", coordonnees: [{lon}, 5.30], altitude: {alt}, theme: "T"}}'

    def write(*stages):
        lines = [line.format(id=i, lon=lon, alt=alt) for i, lon, alt in stages]
        (folder / "villes.yaml").write_text("etapes:\n" + "\n".join(lines), encoding="utf-8")

    write((1, -4.01, 10), (2, -4.02, 25))
    assert list(aventure.load_towns(tmp_path)) == [1, 2]
    write((1, 2.35, 10))  # Paris
    with pytest.raises(ValueError, match="hors d'Abidjan"):
        aventure.load_towns(tmp_path)
    write((1, -4.01, 30), (2, -4.02, 25))
    with pytest.raises(ValueError, match="monter"):
        aventure.load_towns(tmp_path)


def test_repository_stages_match_the_ten_challenges():
    towns = aventure.load_towns(REPO_CONTENT)
    assert list(towns) == list(range(1, 11))
    assert towns[1].quartier == "Adjamé" and towns[10].quartier.startswith("Yopougon")
    assert {lab.aventure.ville for lab in LABS.values()} == set(towns)
    # Une étude de cas déclarée prête pointe vers un défi de la même étape.
    for town in towns.values():
        if town.defi_etude in LABS:
            assert LABS[town.defi_etude].aventure.ville == town.id
    # Aucun nom de client réel dans les études de cas.
    text = (REPO_CONTENT / "aventure" / "villes.yaml").read_text(encoding="utf-8").lower()
    assert "edilac" not in text and "sandra" not in text


def test_a_retired_challenge_leaves_the_adventure():
    assert "v01-m01" not in LABS  # remplacé par l'étude de cas du Dépôt Forum, mais conservé sur disque
    assert (REPO_CONTENT / "aventure" / "defis" / "v01-m01" / "defi.yaml").is_file()


def test_hints_are_bought_one_by_one(client, make_user, db):
    user = make_user()
    csrf = login(client)
    first = client.post("/aventure/defis/v01-m02/indice", headers={"X-CSRF-Token": csrf}).json()
    assert len(first["indices"]) == 1 and first["nb_indices"] == 4
    client.post("/aventure/defis/v01-m02/indice", headers={"X-CSRF-Token": csrf})
    assert len(client.get("/aventure/defis/v01-m02").json()["indices"]) == 2
    assert db.get(AdventureProgress, (user.id, "v01-m02", "19")).hints_used == 2
    assert client.get("/aventure/defis/v01-m02").json()["explication"] is None  # révélée une fois résolu


def test_mountain_leaderboard_ranks_total_best_scores(client, make_user, db, clock):
    user = make_user(pseudo="awa", leaderboard_opt_in=True)
    rival = make_user(email="rival@academy-demo.ci", pseudo="rival", leaderboard_opt_in=True)
    make_user(email="discret@academy-demo.ci", pseudo="discret")  # sans participation : invisible
    db.add_all(
        [
            AdventureProgress(user_id=user.id, code="v01-m02", odoo_version="19", best_score=70, best_fixed=1),
            AdventureProgress(user_id=rival.id, code="v01-m02", odoo_version="19", best_score=90, best_fixed=2),
        ]
    )
    db.commit()
    login(client)
    board = client.get("/classement?vue=montagne").json()
    assert [(r["pseudo"], r["points"], r["rang"]) for r in board["lignes"]] == [("rival", 90, 1), ("awa", 70, 2)]
    assert "email" not in str(board)


def test_ten_challenges_climb_in_difficulty():
    assert sorted(LABS) == ["v01-m02"] + [f"v{n:02d}-m01" for n in range(2, 11)]
    ordered = [LABS[k].aventure for k in sorted(LABS)]
    assert [a.ville for a in ordered] == list(range(1, 11))
    assert [a.points for a in ordered] == [100 + 10 * i for i in range(10)]
    assert [a.detail for a in ordered] == sorted(a.detail for a in ordered)  # de moins en moins détaillé
    assert ordered[0].detail == 1 and ordered[-1].detail == 4
    assert ordered[-1].problemes >= 6 and ordered[-1].temps_reference_minutes >= 60
    assert ordered[0].problemes < ordered[-1].problemes
    for lab in LABS.values():
        assert lab.seed_mode == "rpc" and lab.aventure.problemes >= 2 and len(lab.aventure.indices) >= 2
