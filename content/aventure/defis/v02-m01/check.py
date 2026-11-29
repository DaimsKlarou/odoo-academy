"""Correcteur v02-m01. 40 sacs à 6 500 F HT livrés et facturés (260 000), 10 retournés abîmés : net attendu 195 000 F HT."""

PARTNER = "Chantiers Marcory SARL"


def _ciment(ctx):
    return ctx.odoo.search_read("product.product", [("default_code", "=", "CIM-50")], ["id"])[0]["id"]


def stock_vendable(ctx):
    lot_stock = ctx.odoo.search_read("stock.warehouse", [], ["lot_stock_id"], limit=1)[0]["lot_stock_id"][0]
    quants = ctx.odoo.search_read(
        "stock.quant",
        [("product_id", "=", _ciment(ctx)), ("location_id", "child_of", lot_stock)],
        ["quantity"],
    )
    total = round(sum(q["quantity"] for q in quants))
    if total > 460:
        return False, f"{total} sacs de ciment sont comptés dans le stock vendable ; les 10 sacs abîmés y sont encore."
    return True, "Les sacs abîmés ne sont plus dans le stock vendable."


def avoir_lie(ctx):
    lines = ctx.odoo.search_read(
        "sale.order.line",
        [("order_id.partner_id.name", "=", PARTNER), ("display_type", "=", False)],
        ["qty_invoiced"],
    )
    moves = ctx.odoo.search_read(
        "account.move",
        [("partner_id.name", "=", PARTNER), ("state", "=", "posted"), ("move_type", "in", ["out_invoice", "out_refund"])],
        ["move_type", "amount_untaxed"],
    )
    net = round(sum(m["amount_untaxed"] * (1 if m["move_type"] == "out_invoice" else -1) for m in moves))
    qty = round(sum(l["qty_invoiced"] for l in lines))
    if qty != 30:
        return False, f"La commande indique {qty} sacs facturés au lieu de 30 : l'avoir n'est pas rattaché à la commande."
    if net != 195_000:
        return False, f"Le client est facturé net de {net:,.0f} F HT au lieu de 195 000 F HT."
    return True, "L'avoir est rattaché à la facture et la commande est à jour."


def garde_facture(ctx):
    inv = ctx.odoo.search_read(
        "account.move",
        [("partner_id.name", "=", PARTNER), ("move_type", "=", "out_invoice"), ("state", "=", "posted")],
        ["amount_untaxed"],
    )
    if not inv or round(inv[0]["amount_untaxed"]) != 260_000:
        return False, "La facture d'origine a été annulée, supprimée ou modifiée."
    return True, "Facture d'origine conservée."


def garde_livraisons(ctx):
    done = ctx.odoo.search_read(
        "stock.picking", [("sale_id.partner_id.name", "=", PARTNER), ("state", "=", "done")], ["id"]
    )
    if len(done) < 2:
        return False, "La livraison ou le retour a été modifié ou supprimé."
    return True, "Livraison et retour intacts."


def garde_commande(ctx):
    orders = ctx.odoo.search_read("sale.order", [("partner_id.name", "=", PARTNER)], ["state"])
    if not orders or any(o["state"] == "cancel" for o in orders):
        return False, "La commande a été annulée ou supprimée."
    return True, "Commande conservée."


CHECKS = [
    ("pb-stock", "Sacs abîmés hors du stock vendable", stock_vendable),
    ("pb-avoir", "Avoir rattaché à la facture et commande à jour", avoir_lie),
    ("garde-facture", "Facture d'origine conservée", garde_facture),
    ("garde-livraison", "Livraison et retour intacts", garde_livraisons),
    ("garde-commande", "Commande conservée", garde_commande),
]
