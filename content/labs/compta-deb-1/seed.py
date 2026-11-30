"""État initial : une facture fournisseur à valider, une facture client à encaisser, une facture émise par erreur
et une facture d'achat à corriger. Données fictives."""


def _id(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def _move(odoo, move_type, partner, lines, ref, post):
    vals = {
        "move_type": move_type,
        "partner_id": partner,
        "invoice_date": "2026-11-05",
        "ref": ref,
        "invoice_line_ids": [(0, 0, line) for line in lines],
    }
    if move_type.startswith("out_"):
        vals["invoice_date_due"] = "2026-12-05"
    move = odoo.call("account.move", "create", vals_list=[vals])[0]
    if post:
        odoo.call("account.move", "action_post", ids=[move])
    return move


def seed(odoo):
    ciment = _id(odoo, "product.product", [("default_code", "=", "CIM-50")])
    fer = _id(odoo, "product.product", [("default_code", "=", "FER-10")])
    vridi = _id(odoo, "res.partner", [("name", "=", "Cimenterie de Vridi")])
    btp = _id(odoo, "res.partner", [("name", "=", "BTP Cocody SARL")])
    adjame = _id(odoo, "res.partner", [("name", "=", "Quincaillerie Adjamé")])
    ferronnerie = _id(odoo, "res.partner", [("name", "=", "Ferronnerie du Plateau")])

    # Facture fournisseur saisie mais en brouillon : 100 sacs à 4 000 F = 400 000 F HT.
    _move(odoo, "in_invoice", vridi, [{"product_id": ciment, "quantity": 100, "price_unit": 4000}], "VRI-2026-114", False)
    # Facture client validée, en attente d'encaissement : 50 sacs à 6 500 F = 325 000 F HT.
    _move(odoo, "out_invoice", btp, [{"product_id": ciment, "quantity": 50, "price_unit": 6500}], "", True)
    # Facture émise par erreur : 200 000 F HT (validée).
    _move(odoo, "out_invoice", adjame, [{"product_id": fer, "quantity": 50, "price_unit": 4000}], "", True)
    # Facture d'achat validée : 60 barres à 3 000 F = 180 000 F HT.
    _move(odoo, "in_invoice", ferronnerie, [{"product_id": fer, "quantity": 60, "price_unit": 3000}], "FP-2026-087", True)
