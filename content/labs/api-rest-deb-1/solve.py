"""Bonne correction de api-rest-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

Importe le fichier d'export par l'API, de façon rejouable : on cherche avant de créer (commande par référence,
client par e-mail). Le script est volontairement exécuté deux fois par la preuve pour vérifier l'idempotence.
"""

import json
from pathlib import Path


def _import(odoo, data):
    skus = [p["sku"] for p in data["produits"]]
    products = {
        p["default_code"]: p["id"]
        for p in odoo.search_read("product.product", [("default_code", "in", skus)], ["default_code"])
    }
    existing = {
        o["client_order_ref"]
        for o in odoo.search_read("sale.order", [("client_order_ref", "like", "WEB-")], ["client_order_ref"])
    }
    partners = {
        p["email"]: p["id"] for p in odoo.search_read("res.partner", [("email", "!=", False)], ["email"])
    }
    for commande in data["commandes"]:
        if commande["ref"] in existing:
            continue
        client = commande["client"]
        if client["email"] not in partners:
            partners[client["email"]] = odoo.call(
                "res.partner", "create", vals_list=[{"name": client["nom"], "email": client["email"]}]
            )[0]
        odoo.call(
            "sale.order",
            "create",
            vals_list=[
                {
                    "partner_id": partners[client["email"]],
                    "client_order_ref": commande["ref"],
                    "order_line": [
                        (0, 0, {"product_id": products[ligne["sku"]], "product_uom_qty": ligne["qte"]})
                        for ligne in commande["lignes"]
                    ],
                }
            ],
        )
        existing.add(commande["ref"])


def solve(odoo):
    data = json.loads(Path(__file__).with_name("data.json").read_text(encoding="utf-8"))
    _import(odoo, data)
    _import(odoo, data)  # relance de l'import : ne doit rien créer de plus
