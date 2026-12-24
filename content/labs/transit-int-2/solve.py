"""Bonne correction de transit-int-2 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _un(odoo, modele, domaine):
    return odoo.search_read(modele, domaine, ["id"], limit=1)[0]["id"]


def _cout(odoo, reception, lignes):
    """Un coût d'approche : lignes (article, montant, clé), calculé puis validé."""
    compte = odoo.search_read(
        "stock.landed.cost.lines", [("product_id.name", "=", "Fret maritime")], ["account_id"], limit=1
    )[0]["account_id"][0]
    valeurs = {
        "date": "2026-10-31",
        "picking_ids": [[6, 0, [reception]]],
        "cost_lines": [
            [
                0,
                0,
                {
                    "product_id": _un(odoo, "product.product", [("name", "=", nom)]),
                    "name": nom,
                    "price_unit": montant,
                    "split_method": cle,
                    "account_id": compte,
                },
            ]
            for nom, montant, cle in lignes
        ],
    }
    piece = odoo.call("stock.landed.cost", "create", vals_list=[valeurs])
    odoo.call("stock.landed.cost", "compute_landed_cost", ids=piece)
    odoo.call("stock.landed.cost", "button_validate", ids=piece)


def solve(odoo):
    reception = _un(odoo, "stock.picking", [("origin", "like", "CMGU7702416")])
    # Annuler l'effet du coût faux avec la même clé, puis repartir des factures.
    _cout(
        odoo,
        reception,
        [
            ("Fret maritime", -2_500_000, "equal"),
            ("Droits de douane", -1_500_000, "equal"),
            ("TVA à l'importation", -2_520_000, "equal"),
        ],
    )
    _cout(
        odoo,
        reception,
        [
            ("Fret maritime", 2_500_000, "by_weight"),
            ("Droits de douane", 1_500_000, "by_current_cost_price"),
            ("Manutention au port", 500_000, "by_weight"),
        ],
    )
    for nom, cle in (
        ("Fret maritime", "by_weight"),
        ("Manutention au port", "by_weight"),
        ("Droits de douane", "by_current_cost_price"),
    ):
        article = _un(odoo, "product.product", [("name", "=", nom)])
        odoo.call("product.product", "write", ids=[article], vals={"split_method_landed_cost": cle})
    article = _un(odoo, "product.product", [("name", "=", "TVA à l'importation")])
    odoo.call("product.product", "write", ids=[article], vals={"landed_cost_ok": False})
    odoo.call(
        "stock.picking",
        "message_post",
        ids=[reception],
        message_type="comment",
        body="Coût juste du grès en stock : 8 265 FCFA le m². Les 600 m² livrés avaient été comptés à 7 940 FCFA : "
        "il manquait 195 000 FCFA dans leur coût.",
    )
