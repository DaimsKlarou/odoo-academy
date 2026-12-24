"""Bonne correction de transit-deb-2 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""

FRAIS = (
    ("Fret maritime", 3_600_000, "by_volume"),
    ("Droits et taxes de douane", 1_950_000, "by_current_cost_price"),
    ("Manutention portuaire", 600_000, "by_weight"),
)


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def commander(odoo):
    [fournisseur] = _ids(odoo, "res.partner", [("name", "=", "Cerámica Sol y Barro")])
    [euro] = _ids(odoo, "res.currency", [("name", "=", "EUR")])
    [fob] = _ids(odoo, "account.incoterms", [("code", "=", "FOB")])
    lignes = []
    for nom, quantite, prix in (("Carrelage grès 60x60", 1200, 8), ("Lavabo céramique", 300, 20)):
        [article] = _ids(odoo, "product.product", [("name", "=", nom)])
        lignes.append((0, 0, {"product_id": article, "product_qty": quantite, "price_unit": prix}))
    commande = odoo.call(
        "purchase.order",
        "create",
        vals_list=[
            {
                "partner_id": fournisseur,
                "currency_id": euro,
                "incoterm_id": fob,
                "incoterm_location": "Port de Valence, Incoterms 2020",
                "order_line": lignes,
            }
        ],
    )
    odoo.call("purchase.order", "button_confirm", ids=commande)
    return commande[0]


def recevoir(odoo, commande):
    """Premier conteneur : le carrelage, avec un reliquat. Second conteneur : les lavabos."""
    [premiere] = _ids(odoo, "stock.picking", [("purchase_id", "=", commande)])
    mouvements = odoo.search_read(
        "stock.move", [("picking_id", "=", premiere)], ["product_id", "product_uom_qty"]
    )
    for mouvement in mouvements:
        quantite = mouvement["product_uom_qty"] if "Carrelage" in mouvement["product_id"][1] else 0
        odoo.call("stock.move", "write", ids=[mouvement["id"]], vals={"quantity": quantite, "picked": bool(quantite)})
    action = odoo.call("stock.picking", "button_validate", ids=[premiere])
    if isinstance(action, dict):
        contexte = action["context"]
        assistant = odoo.call(
            "stock.backorder.confirmation",
            "create",
            vals_list=[{"pick_ids": [(6, 0, [premiere])]}],
            context=contexte,
        )
        odoo.call("stock.backorder.confirmation", "process", ids=assistant, context=contexte)
    [seconde] = _ids(odoo, "stock.picking", [("purchase_id", "=", commande), ("state", "!=", "done")])
    for mouvement in odoo.search_read("stock.move", [("picking_id", "=", seconde)], ["product_uom_qty"]):
        odoo.call(
            "stock.move", "write", ids=[mouvement["id"]],
            vals={"quantity": mouvement["product_uom_qty"], "picked": True},
        )  # fmt: skip
    odoo.call("stock.picking", "button_validate", ids=[seconde])
    return [premiere, seconde]


def repartir(odoo, receptions, frais=FRAIS):
    lignes = []
    for nom, montant, methode in frais:
        [article] = _ids(odoo, "product.product", [("name", "=", nom)])
        odoo.call(
            "product.product", "write", ids=[article],
            vals={"landed_cost_ok": True, "split_method_landed_cost": methode},
        )  # fmt: skip
        lignes.append((0, 0, {"product_id": article, "name": nom, "price_unit": montant, "split_method": methode}))
    cout = odoo.call(
        "stock.landed.cost", "create", vals_list=[{"picking_ids": [(6, 0, receptions)], "cost_lines": lignes}]
    )
    odoo.call("stock.landed.cost", "compute_landed_cost", ids=cout)
    odoo.call("stock.landed.cost", "button_validate", ids=cout)


def solve(odoo):
    lavabo = _ids(odoo, "product.product", [("name", "=", "Lavabo céramique")])
    odoo.call("product.product", "write", ids=lavabo, vals={"weight": 20, "volume": 0.15})
    repartir(odoo, recevoir(odoo, commander(odoo)))
