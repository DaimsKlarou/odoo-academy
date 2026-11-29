"""Correcteur v05-m01. Facture client 200 000 HT / 236 000 TTC ; peinture 20 × 25 000 = 500 000 HT ; facture ciment 450 000 HT."""

REF = "FAC-2026-0412"


def paiement_rapproche(ctx):
    inv = ctx.odoo.search_read(
        "account.move",
        [("partner_id.name", "=", "Distribution Treichville SARL"), ("move_type", "=", "out_invoice"), ("state", "=", "posted")],
        ["payment_state", "amount_residual"],
    )
    if not inv:
        return False, "La facture du client est introuvable ou n'est plus comptabilisée."
    if inv[0]["payment_state"] not in ("paid", "in_payment") or round(inv[0]["amount_residual"]) != 0:
        return False, f"La facture du client reste ouverte ({round(inv[0]['amount_residual']):,} F restants) malgré le paiement reçu."
    return True, "Le paiement est rapproché de la facture."


def tva_peinture(ctx):
    product = ctx.odoo.search_read("product.product", [("default_code", "=", "PEI-20")], ["taxes_id"])[0]
    taxes = ctx.odoo.search_read(
        "account.tax", [("id", "in", product["taxes_id"]), ("type_tax_use", "=", "sale"), ("amount", "=", 18)], ["id"]
    )
    if not taxes:
        return False, "L'article « Peinture façade » n'a pas de TVA de vente à 18 %."
    inv = ctx.odoo.search_read(
        "account.move",
        [("partner_id.name", "=", "Immobilière Plateau SA"), ("move_type", "=", "out_invoice"), ("state", "!=", "cancel")],
        ["amount_untaxed", "amount_tax"],
    )
    if not inv or round(inv[0]["amount_untaxed"]) != 500_000:
        return False, "La facture de peinture a disparu ou son montant HT a été modifié."
    if round(inv[0]["amount_tax"]) != 90_000:
        return False, f"La facture de peinture porte {round(inv[0]['amount_tax']):,} F de TVA au lieu de 90 000 F."
    return True, "La peinture et sa facture portent la TVA à 18 %."


def doublon_fournisseur(ctx):
    bills = ctx.odoo.search_read(
        "account.move",
        [("partner_id.name", "=", "Cimenterie de Vridi"), ("move_type", "=", "in_invoice"), ("ref", "=", REF), ("state", "=", "posted")],
        ["amount_total"],
    )
    if len(bills) != 1:
        return False, f"{len(bills)} factures comptabilisées portent la référence {REF} au lieu d'une seule."
    return True, "La facture du fournisseur n'est comptabilisée qu'une fois."


def garde_pieces(ctx):
    bills = ctx.odoo.search_read(
        "account.move", [("partner_id.name", "=", "Cimenterie de Vridi"), ("ref", "=", REF)], ["id"], context={"active_test": False}
    )
    if len(bills) < 2:
        return False, "Une des factures fournisseur saisies a été supprimée (il fallait l'annuler)."
    return True, "Toutes les pièces fournisseur sont conservées."


def garde_paiement(ctx):
    pay = ctx.odoo.search_read(
        "account.payment", [("partner_id.name", "=", "Distribution Treichville SARL"), ("state", "!=", "canceled")], ["amount"]
    )
    inv = ctx.odoo.search_read(
        "account.move", [("partner_id.name", "=", "Distribution Treichville SARL"), ("move_type", "=", "out_invoice")], ["state", "amount_total"]
    )
    if not pay or round(pay[0]["amount"]) != 236_000 or not inv or inv[0]["state"] != "posted" or round(inv[0]["amount_total"]) != 236_000:
        return False, "Le paiement ou la facture du client a été supprimé, annulé ou modifié."
    return True, "Paiement et facture du client conservés."


CHECKS = [
    ("pb-paiement", "Problème 1", paiement_rapproche),
    ("pb-tva", "Problème 2", tva_peinture),
    ("pb-doublon", "Problème 3", doublon_fournisseur),
    ("garde-pieces", "Pièces fournisseur conservées", garde_pieces),
    ("garde-paiement", "Paiement et facture client conservés", garde_paiement),
]
