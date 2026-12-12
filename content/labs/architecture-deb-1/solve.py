"""Bonne correction de architecture-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""

ADRESSE = "https://erp.kouadio-transports.example"


def _set_param(odoo, key, value):
    rows = odoo.search_read("ir.config_parameter", [("key", "=", key)], ["id"])
    if rows:
        odoo.call("ir.config_parameter", "write", ids=[rows[0]["id"]], vals={"value": value})
    else:
        odoo.call("ir.config_parameter", "create", vals_list=[{"key": key, "value": value}])


def _cron_id(odoo, name):
    return odoo.search_read("ir.cron", [("name", "=", name)], ["id"], context={"active_test": False})[0]["id"]


def solve(odoo):
    odoo.call("ir.cron", "write", ids=[_cron_id(odoo, "Relance des devis expirés")], vals={"active": True})
    odoo.call(
        "ir.cron",
        "write",
        ids=[_cron_id(odoo, "Recalcul des statistiques de flotte")],
        vals={"interval_number": 1, "interval_type": "days"},
    )
    _set_param(odoo, "web.base.url", ADRESSE)
    _set_param(odoo, "web.base.url.freeze", "True")
