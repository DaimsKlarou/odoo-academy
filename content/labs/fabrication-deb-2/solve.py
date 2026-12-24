"""Bonne correction de fabrication-deb-2 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _un(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], order="id", limit=1)[0]["id"]


def produire(odoo, source, quantite, consommations, reliquat=False):
    ordre = _un(odoo, "mrp.production", [("origin", "=", source)])
    odoo.call("mrp.production", "write", ids=[ordre], vals={"qty_producing": quantite})
    for code, consomme in consommations.items():
        mouvement = _un(
            odoo, "stock.move", [("raw_material_production_id", "=", ordre), ("product_id.default_code", "=", code)]
        )
        odoo.call("stock.move", "write", ids=[mouvement], vals={"quantity": consomme, "picked": True})
    contexte = {"skip_consumption": True}
    if reliquat:
        contexte.update({"skip_backorder": True, "mo_ids_to_backorder": [ordre]})
    odoo.call("mrp.production", "button_mark_done", ids=[ordre], context=contexte)
    return ordre


def solve(odoo):
    matin = _un(odoo, "mrp.production", [("origin", "=", "Équipe du matin")])
    moulage = _un(odoo, "mrp.workorder", [("production_id", "=", matin)])
    odoo.call("mrp.workorder", "write", ids=[moulage], vals={"duration": 130})
    produire(odoo, "Équipe du matin", 500, {"CIM-50": 21, "SAB-LAG": 5})

    rebut = odoo.call(
        "stock.scrap",
        "create",
        vals_list=[
            {
                "product_id": _un(odoo, "product.product", [("default_code", "=", "PAR-15")]),
                "scrap_qty": 12,
                "production_id": matin,
            }
        ],
    )
    odoo.call("stock.scrap", "action_validate", ids=rebut)

    produire(odoo, "Chantier de l'école", 260, {"CIM-50": 31.2, "SAB-LAG": 5.2}, reliquat=True)

    poste = _un(odoo, "mrp.workcenter", [("code", "=", "PR2")])
    motif = odoo.search_read(
        "ir.model.data", [("module", "=", "mrp"), ("name", "=", "block_reason1")], ["res_id"]
    )[0]["res_id"]
    arret = odoo.call(
        "mrp.workcenter.productivity",
        "create",
        vals_list=[{"workcenter_id": poste, "loss_id": motif, "description": "Courroie cassée à 14 h"}],
    )
    odoo.call("mrp.workcenter.productivity", "button_block", ids=arret)
    odoo.call(
        "maintenance.request",
        "create",
        vals_list=[
            {
                "name": "Courroie cassée, presse n° 2",
                "equipment_id": _un(odoo, "maintenance.equipment", [("serial_no", "=", "PV-02")]),
                "maintenance_type": "corrective",
            }
        ],
    )
