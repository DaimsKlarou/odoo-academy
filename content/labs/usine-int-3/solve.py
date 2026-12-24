"""Bonne correction de usine-int-3 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""

RAPPELS = (
    ("Supermarché Les Rôniers", "NM-201", 70),
    ("Hôtel Baie Claire", "NM-202", 40),
    ("Cantine Les Petits Baobabs", "CM-077", 30),
)


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def solve(odoo):
    [entrepot] = odoo.search_read("stock.warehouse", [], ["view_location_id"], order="id", limit=1)
    [zone] = odoo.call(
        "stock.location",
        "create",
        vals_list=[{"name": "Rappels", "location_id": entrepot["view_location_id"][0], "usage": "internal"}],
    )
    quants = _ids(
        odoo,
        "stock.quant",
        [
            ("lot_id.name", "in", ["PM-0412", "BN-31", "NM-201", "NM-202", "CM-077"]),
            ("location_id.usage", "=", "internal"),
            ("quantity", ">", 0),
        ],
    )
    assistant = odoo.call(
        "stock.quant.relocate",
        "create",
        vals_list=[{"quant_ids": [[6, 0, quants]], "dest_location_id": zone, "message": "Rappel PM-0412"}],
    )
    odoo.call("stock.quant.relocate", "action_relocate_quants", ids=assistant)

    [lot] = odoo.search_read("stock.lot", [("name", "=", "PM-0412")], ["product_id"])
    [produit] = odoo.search_read("product.product", [("id", "=", lot["product_id"][0])], ["product_tmpl_id"])
    odoo.call(
        "quality.alert",
        "create",
        vals_list=[
            {
                "title": "Lot PM-0412 rejeté par le laboratoire",
                "product_tmpl_id": produit["product_tmpl_id"][0],
                "product_id": lot["product_id"][0],
                "lot_ids": [[6, 0, [lot["id"]]]],
                "description": "Début de fermentation. Lots touchés : BN-31, NM-201, NM-202, CM-077.",
            }
        ],
    )
    for client, nom_lot, quantite in RAPPELS:
        bon = _ids(odoo, "stock.picking", [("partner_id.name", "=", client), ("state", "=", "done")])
        odoo.call(
            "stock.picking",
            "message_post",
            ids=bon,
            body=f"Rappel de produit : retirez de la vente les {quantite} unités du lot {nom_lot}.",
            message_type="comment",
        )
