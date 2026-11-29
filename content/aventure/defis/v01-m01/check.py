"""Correcteur v01-m01 (exécuté par l'API, hors du lab).

Montants (TVA 18 %) : facture initiale 860 000 F HT (100 × 6 500 + 50 × 4 200) ; sacs retournés : 20 × 6 500 = 130 000.
Net attendu après régularisation : 730 000 F HT.
"""


def _net_invoiced(ctx):
    partner = ctx.odoo.search_read("res.partner", [("name", "=", "BTP Cocody SARL")], ["id"])[0]["id"]
    moves = ctx.odoo.search_read(
        "account.move",
        [("partner_id", "=", partner), ("state", "=", "posted"), ("move_type", "in", ["out_invoice", "out_refund"])],
        ["move_type", "amount_untaxed"],
    )
    return round(sum(m["amount_untaxed"] * (1 if m["move_type"] == "out_invoice" else -1) for m in moves))


def facture_regularisee(ctx):
    net = _net_invoiced(ctx)
    if net != 730_000:
        return False, f"Le client est facturé net de {net:,.0f} F HT ; il a gardé 80 sacs de ciment et 50 barres (730 000 F HT)."
    return True, "Le client n'est facturé que pour ce qu'il a conservé."


def politique_corrigee(ctx):
    ciment = ctx.odoo.search_read("product.product", [("default_code", "=", "CIM-50")], ["invoice_policy"])[0]
    if ciment["invoice_policy"] != "delivery":
        return False, "La politique de facturation du ciment facture toujours les quantités commandées."
    return True, "Le ciment est facturé sur les quantités livrées."


def garde_livraisons(ctx):
    pickings = ctx.odoo.search_read(
        "stock.picking", [("sale_id.partner_id.name", "=", "BTP Cocody SARL")], ["state", "return_id"]
    )
    done = [p for p in pickings if p["state"] == "done"]
    if len(done) < 2:
        return False, "Les mouvements de livraison et de retour ont été modifiés ou supprimés."
    return True, "Livraison et retour intacts."


def garde_commande(ctx):
    orders = ctx.odoo.search_read("sale.order", [("partner_id.name", "=", "BTP Cocody SARL")], ["state"])
    if not orders or any(o["state"] == "cancel" for o in orders):
        return False, "La commande a été annulée ou supprimée."
    return True, "Commande conservée."


CHECKS = [
    ("pb-facture", "Facture régularisée", facture_regularisee),
    ("pb-politique", "Politique de facturation du ciment", politique_corrigee),
    ("garde-livraison", "Livraison et retour intacts", garde_livraisons),
    ("garde-commande", "Commande conservée", garde_commande),
]
