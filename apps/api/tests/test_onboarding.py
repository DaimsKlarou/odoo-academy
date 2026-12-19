"""Questionnaire d'orientation et parcours recommandé."""

from app.domain import parcours
from tests.conftest import login

PROFILE = {
    "version": "inconnue",
    "objectif": "nouveau_metier",
    "poste": "developpeur",
    "niveaux": {"odoo": "aucun", "python": "debutant", "sql": "aucun", "linux": "aucun"},
    "modules_prioritaires": ["paie"],
    "secteur": "services",
    "minutes_par_jour": 60,
}

# --- Règles pures ---------------------------------------------------------------------------------------------


def test_unknown_version_defaults_to_latest():
    assert parcours.choisir_version("inconnue")[0] == "19"
    assert parcours.choisir_version("17")[0] == "17"


def test_priority_module_comes_after_its_prerequisites():
    order = [m.code for m in parcours.ordonner_modules(["paie"])]
    # La paie exige employés, congés, présence et comptabilité (qui exige ventes et achats, qui exigent contacts).
    for prerequis in ("contacts", "employes", "conges", "presence", "ventes", "achats", "compta"):
        assert order.index(prerequis) < order.index("paie")
    assert order.index("paie") < order.index("crm")  # le prioritaire passe avant le reste du programme
    assert sorted(order) == sorted(parcours.MODULE_CODES)  # tout le programme, sans doublon


def test_sector_drives_priorities_when_none_chosen():
    result = parcours.recommander("19", "poste_actuel", "consultant", PROFILE["niveaux"], [], "industrie")
    first_priority = next(m for m in result.modules if m.raison == "Module prioritaire pour vous")
    assert first_priority.code == "achats"


def test_role_sets_foundations_target_grade_and_advice():
    result = parcours.recommander("18", "certification", "developpeur", PROFILE["niveaux"], [], "autre")
    assert result.odoo_version == "18"
    assert [f["code"] for f in result.fondations][:2] == ["F1", "F2"]
    assert result.grade_cible == 5
    assert any("Python" in conseil for conseil in result.conseils)
    assert any("Odoo 18 uniquement" in conseil for conseil in result.conseils)


# --- API ------------------------------------------------------------------------------------------------------


def test_profile_is_required_before_parcours(client, make_user):
    make_user()
    login(client)
    assert client.get("/me/profile").status_code == 404
    assert client.get("/me/parcours").status_code == 404


def test_save_profile_and_get_parcours(client, make_user, db):
    user = make_user()
    csrf = login(client)
    saved = client.put("/me/profile", json=PROFILE, headers={"X-CSRF-Token": csrf})
    assert saved.status_code == 200, saved.text
    assert saved.json()["odoo_version"] == "19"
    db.refresh(user)
    assert user.daily_goal_minutes == 60  # l'objectif quotidien suit le temps disponible

    result = client.get("/me/parcours").json()
    assert result["odoo_version"] == "19"
    assert result["poste"] == "Développeur Odoo"
    assert result["modules"][-1]["code"] != "paie"

    changed = client.put("/me/profile", json={**PROFILE, "version": "17"}, headers={"X-CSRF-Token": csrf})
    assert changed.json()["odoo_version"] == "17"  # la version se change à tout moment


def test_profile_validation(client, make_user):
    make_user()
    csrf = login(client)
    headers = {"X-CSRF-Token": csrf}
    assert client.put("/me/profile", json={**PROFILE, "version": "16"}, headers=headers).status_code == 422
    assert client.put("/me/profile", json={**PROFILE, "minutes_par_jour": 10}, headers=headers).status_code == 422
    assert (
        client.put("/me/profile", json={**PROFILE, "modules_prioritaires": ["helpdesk"]}, headers=headers).status_code == 422
    )
    assert client.put("/me/profile", json={**PROFILE, "xp": 1000}, headers=headers).status_code == 422
    assert client.put("/me/profile", json=PROFILE).status_code == 403  # CSRF
