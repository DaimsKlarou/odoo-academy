"""Bonne correction de usine-int-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""

NOTE = """Goulot : l'injection.
Besoin machine avant le plan : 92,5 h
Besoin machine après le plan : 75,5 h
Heures supplémentaires : 7 h"""


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def solve(odoo):
    [injection] = _ids(odoo, "mrp.workcenter", [("code", "=", "INJ")])
    [atelier] = _ids(odoo, "resource.calendar", [("name", "ilike", "deux équipes")])
    odoo.call("mrp.workcenter", "write", ids=[injection], vals={"resource_calendar_id": atelier})

    bassine = [("workcenter_id", "=", injection), ("bom_id.product_tmpl_id.default_code", "=", "BASSINE")]
    odoo.call(
        "mrp.routing.workcenter",
        "write",
        ids=_ids(odoo, "mrp.routing.workcenter", bassine),
        vals={"time_cycle_manual": 160},
    )
    ordres = _ids(odoo, "mrp.production", [("product_id.default_code", "=", "BASSINE")])
    odoo.call("mrp.production", "action_update_bom", ids=ordres)

    double = _ids(odoo, "mrp.production", [("origin", "=", "CMD-103")])[-1:]
    odoo.call("mrp.production", "action_cancel", ids=double)

    report = _ids(odoo, "mrp.production", [("origin", "=", "CMD-104")])
    odoo.call("mrp.production", "write", ids=report, vals={"date_start": "2027-01-18 06:00:00"})

    odoo.call("mrp.workcenter", "message_post", ids=[injection], body=NOTE)
