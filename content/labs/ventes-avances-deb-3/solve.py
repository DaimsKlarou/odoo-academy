"""Bonne correction de ventes-avances-deb-3 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _id(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"])[0]["id"]


def solve(odoo):
    kit = _id(odoo, "product.product", [("name", "=", "Kit solaire")])
    plans = []
    for nom, login, ligne in (
        ("Adama, 3 % du facturé", "adama.sangare", {"type": "amount_invoiced", "rate": 0.03}),
        # Le taux s'affiche en pourcentage : 2 000 FCFA par unité se saisit 200 000 %.
        ("Yves, kits solaires", "yves.tano", {"type": "qty_invoiced", "rate": 2000, "product_id": kit}),
    ):
        plans += odoo.call(
            "sale.commission.plan",
            "create",
            vals_list=[
                {
                    "name": nom,
                    "type": "achieve",
                    "user_type": "person",
                    "periodicity": "month",
                    "date_from": "2026-01-01",
                    "date_to": "2026-12-31",
                    "achievement_ids": [[0, 0, ligne]],
                    "user_ids": [[0, 0, {"user_id": _id(odoo, "res.users", [("login", "=", login)])}]],
                }
            ],
        )
    clarisse = _id(odoo, "sale.commission.plan", [("name", "=", "Objectif Clarisse")])
    for modele, valeurs in (
        ("sale.commission.plan.achievement", {"rate": 1}),
        ("sale.commission.plan.target", {"amount": 5000000}),
    ):
        ids = [r["id"] for r in odoo.search_read(modele, [("plan_id", "=", clarisse)], ["id"])]
        odoo.call(modele, "write", ids=ids, vals=valeurs)
    odoo.call("sale.commission.plan", "action_approve", ids=[*plans, clarisse])
