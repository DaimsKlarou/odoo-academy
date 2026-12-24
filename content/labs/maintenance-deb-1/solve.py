"""Bonne correction de maintenance-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _ids(odoo, model, domain, **kw):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], **kw)]


def solve(odoo):
    [kacou] = _ids(odoo, "res.users", [("login", "=", "desire.kacou")])
    [tape] = _ids(odoo, "res.users", [("login", "=", "odile.tape")])
    [equipe] = odoo.call(
        "maintenance.team", "create", vals_list=[{"name": "Froid et cuisson", "member_ids": [[6, 0, [kacou]]]}]
    )
    [mecanique] = _ids(odoo, "maintenance.team", [("name", "=", "Mécanique")])
    [petrins] = _ids(odoo, "maintenance.equipment.category", [("name", "=", "Pétrins")])
    [petrissage] = _ids(odoo, "mrp.workcenter", [("name", "=", "Pétrissage")])
    [cuisson] = _ids(odoo, "mrp.workcenter", [("name", "=", "Cuisson")])
    [petrin] = odoo.call(
        "maintenance.equipment",
        "create",
        vals_list=[
            {
                "name": "Pétrin spiral 2",
                "category_id": petrins,
                "serial_no": "PS-2217",
                "effective_date": "2026-03-15",
                "workcenter_id": petrissage,
                "maintenance_team_id": mecanique,
                "technician_user_id": tape,
                "equipment_assign_to": "other",
            }
        ],
    )
    odoo.call(
        "maintenance.request",
        "create",
        vals_list=[
            {
                "name": "Graissage mensuel",
                "equipment_id": petrin,
                "maintenance_type": "preventive",
                "schedule_date": "2027-06-07 08:00:00",
                "schedule_end": "2027-06-07 10:00:00",
                "recurring_maintenance": True,
                "repeat_interval": 1,
                "repeat_unit": "month",
                "repeat_type": "forever",
            },
            {
                "name": "Remplacement de la voûte du four",
                "maintenance_for": "workcenter",
                "workcenter_id": cuisson,
                "maintenance_type": "preventive",
                "schedule_date": "2027-06-08 08:00:00",
                "schedule_end": "2027-06-08 14:00:00",
                "block_workcenter": True,
            },
        ],
    )
    etapes = _ids(odoo, "maintenance.stage", [("done", "=", False)], order="sequence, id")
    reparees = _ids(odoo, "maintenance.stage", [("done", "=", True)], order="sequence, id")
    panne = _ids(odoo, "maintenance.request", [("name", "=", "Four rotatif 1 : ne chauffe plus")])
    odoo.call(
        "maintenance.request",
        "write",
        ids=panne,
        vals={"maintenance_team_id": equipe, "user_id": kacou, "priority": "3", "stage_id": etapes[1]},
    )
    doublon = _ids(odoo, "maintenance.request", [("name", "=", "Four froid !!!")])
    odoo.call("maintenance.request", "archive_equipment_request", ids=doublon)
    pousse = _ids(odoo, "maintenance.request", [("name", "like", "Chambre de pousse")])
    odoo.call("maintenance.request", "write", ids=pousse, vals={"stage_id": reparees[0]})
