"""Correcteur du lab ventes-deb-1 (exécuté par l'API, hors du lab).

Montants attendus (TVA 18 %) : facture 860 000 F HT (100 × 6 500 + 50 × 4 200) ; avoir 130 000 F HT (20 × 6 500).
"""

CIMENT = "ciment"
FER = "fer à béton"


def _order(ctx, client, states):
    orders = ctx.odoo.search_read(
        "sale.order",
        [("partner_id.name", "ilike", client), ("state", "in", states)],
        ["id", "name", "state", "invoice_status", "order_line"],
        order="id desc",
    )
    return orders[0] if orders else None


def _lines(ctx, order):
    return ctx.odoo.search_read(
        "sale.order.line", [("order_id", "=", order["id"])], ["product_id", "product_uom_qty", "qty_invoiced"]
    )


def _qty(lines, product, field="product_uom_qty"):
    return sum(line[field] for line in lines if product in str(line["product_id"]).lower())


def _invoice(ctx):
    order = _order(ctx, "btp cocody", ["sale"])
    if not order:
        return None, None
    invoices = ctx.odoo.search_read(
        "account.move",
        [("move_type", "=", "out_invoice"), ("state", "=", "posted"), ("invoice_origin", "ilike", order["name"])],
        ["id", "name", "amount_untaxed", "payment_state"],
        order="id",
    )
    return order, invoices[0] if invoices else None


def commande_confirmee(ctx):
    order = _order(ctx, "btp cocody", ["sale"])
    if not order:
        return False, "Aucune commande confirmée pour BTP Cocody SARL (un devis ne suffit pas)."
    lines = _lines(ctx, order)
    # 100 sacs commandés, ou 80 une fois la commande ajustée après le retour.
    if _qty(lines, CIMENT) not in (100, 80) or _qty(lines, FER) != 50:
        return False, "La commande doit contenir 100 sacs de ciment et 50 barres de fer à béton."
    return True, f"Commande {order['name']} confirmée."


def facture_validee(ctx):
    order, invoice = _invoice(ctx)
    if not invoice:
        return False, "Aucune facture client validée (comptabilisée) liée à la commande."
    if round(invoice["amount_untaxed"]) != 860_000:
        return False, f"La facture fait {invoice['amount_untaxed']:,.0f} F HT au lieu de 860 000 F HT (100 sacs et 50 barres)."
    return True, f"Facture {invoice['name']} validée : 860 000 F HT."


def avoir_rattache(ctx):
    _, invoice = _invoice(ctx)
    if not invoice:
        return False, "Il faut d'abord une facture validée."
    refunds = ctx.odoo.search_read(
        "account.move",
        [("move_type", "=", "out_refund"), ("state", "=", "posted"), ("reversed_entry_id", "=", invoice["id"])],
        ["name", "amount_untaxed"],
    )
    if not refunds:
        return False, "Aucun avoir validé rattaché à la facture (créez-le depuis la facture : bouton « Avoir »)."
    total = round(sum(r["amount_untaxed"] for r in refunds))
    if total != 130_000:
        return False, f"L'avoir fait {total:,.0f} F HT au lieu de 130 000 F HT (20 sacs de ciment seulement)."
    return True, "Avoir de 130 000 F HT rattaché à la facture."


def commande_ajustee(ctx):
    order = _order(ctx, "btp cocody", ["sale"])
    if not order:
        return False, "Commande introuvable."
    lines = _lines(ctx, order)
    if _qty(lines, CIMENT) != 80:
        return False, "La commande indique toujours 100 sacs alors que le client en a gardé 80."
    if order["invoice_status"] == "to invoice":
        return False, "La commande apparaît encore « à facturer »."
    return True, "La commande reflète les 80 sacs gardés et n'est plus « à facturer »."


def facture_payee(ctx):
    _, invoice = _invoice(ctx)
    if not invoice:
        return False, "Il faut d'abord une facture validée."
    if invoice["payment_state"] not in ("paid", "in_payment"):
        return False, "La facture n'est pas soldée : l'avoir et le paiement doivent tous deux lui être lettrés."
    return True, "Facture soldée (avoir + paiement)."


def devis_annule(ctx):
    orders = ctx.odoo.search_read("sale.order", [("partner_id.name", "ilike", "quincaillerie adjam")], ["state"])
    if not orders:
        return False, "Le devis de la Quincaillerie Adjamé a été supprimé : la trace est perdue. Il fallait l'annuler."
    if any(o["state"] != "cancel" for o in orders):
        return False, "Le devis de la Quincaillerie Adjamé n'est pas annulé."
    return True, "Devis annulé et conservé."


CHECKS = [
    ("commande", "Commande de BTP Cocody confirmée", commande_confirmee),
    ("facture", "Facture validée (860 000 F HT)", facture_validee),
    ("avoir", "Avoir des 20 sacs rattaché à la facture", avoir_rattache),
    ("ajustement", "Commande ajustée aux 80 sacs gardés", commande_ajustee),
    ("paiement", "Facture soldée", facture_payee),
    ("devis", "Devis refusé annulé, pas supprimé", devis_annule),
]
