"""Bonne correction de planification-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""

NUITS = {7: "Fabrice Zadi", 8: "Brice Yao", 9: "Adama Bamba", 10: "Brice Yao", 11: "Adama Bamba"}


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def _ressource(odoo, nom):
    [r] = odoo.search_read("hr.employee", [("name", "=", nom)], ["resource_id"])
    return r["resource_id"][0]


def solve(odoo):
    [rondier] = _ids(odoo, "planning.role", [("name", "=", "Rondier")])
    [portier] = _ids(odoo, "planning.role", [("name", "=", "Portier")])
    [video] = odoo.call("planning.role", "create", vals_list=[{"name": "Opérateur vidéo"}])
    odoo.call(
        "planning.slot.template",
        "create",
        vals_list=[
            {"start_time": 7, "end_time": 19, "duration_days": 1, "role_id": portier},
            {"start_time": 19, "end_time": 7, "duration_days": 2, "role_id": rondier},
        ],
    )
    [vacation] = odoo.call(
        "resource.calendar",
        "create",
        vals_list=[
            {
                "name": "Vacations 12 h",
                "schedule_type": "flexible",
                "hours_per_day": 12,
                "hours_per_week": 36,
                "tz": "Africa/Abidjan",
            }
        ],
    )
    agents = _ids(odoo, "hr.employee", [("work_email", "like", "@vigie-ebrie.example")])
    odoo.call("hr.employee", "write", ids=agents, vals={"resource_calendar_id": vacation})
    [estelle] = _ids(odoo, "hr.employee", [("name", "=", "Estelle Gnagne")])
    odoo.call(
        "hr.employee",
        "write",
        ids=[estelle],
        vals={"planning_role_ids": [[6, 0, [video]]], "default_planning_role_id": video},
    )

    for jour, nom in NUITS.items():
        poste = _ids(odoo, "planning.slot", [("start_datetime", "=", f"2027-06-{jour:02d} 19:00:00")])
        odoo.call("planning.slot", "write", ids=poste, vals={"resource_id": _ressource(odoo, nom)})
    riviera = _ids(odoo, "planning.slot", [("name", "=", "Accueil, résidence Riviera")])
    odoo.call("planning.slot", "write", ids=riviera, vals={"resource_id": _ressource(odoo, "Hortense Aka")})
    odoo.call(
        "planning.slot",
        "create",
        vals_list=[
            {
                "resource_id": _ressource(odoo, "Estelle Gnagne"),
                "role_id": video,
                "start_datetime": "2027-06-12 07:00:00",
                "end_datetime": "2027-06-12 19:00:00",
            }
        ],
    )
    semaine = _ids(
        odoo,
        "planning.slot",
        [("start_datetime", ">=", "2027-06-07 00:00:00"), ("start_datetime", "<", "2027-06-14 00:00:00")],
    )
    for poste in semaine:
        odoo.call("planning.slot", "action_send", ids=[poste])
