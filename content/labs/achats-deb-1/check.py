"""Correcteur achats-deb-1 (exécuté par l'API, hors du lab).

Montants attendus (TVA 18 %) : facture 150 × 5 000 = 750 000 F HT ; avoir 10 × 5 000 = 50 000 F HT.
"""


def _po(ctx, partner, states=None):
    domain = [("partner_id.name", "ilike", partner)]
    if states:
        domain.append(("state", "in", states))
    rows = ctx.odoo.search_read("purchase.order", domain, ["id", "name", "state"], order="id desc")
    return rows[0] if rows else None


def _ciment_moves(ctx, po, picking_domain):
    return ctx.odoo.search_read(
        "stock.move",
        [("purchase_line_id.order_id", "=", po["id"]), ("product_id.default_code", "=", "CIM-50"), *picking_domain],
        ["quantity", "state", "picking_id"],
    )


def _bills(ctx, po, move_type):
    return ctx.odoo.search_read(
        "account.move",
        [("invoice_line_ids.purchase_line_id.order_id", "=", po["id"]), ("move_type", "=", move_type)],
        ["id", "name", "state", "amount_untaxed", "reversed_entry_id"],
    )


def commande_confirmee(ctx):
    po = _po(ctx, "cimenterie", ["purchase", "done"])
    if not po:
        return False, "La demande de prix de la Cimenterie de Vridi n'est pas confirmée en commande."
    return True, f"Commande {po['name']} confirmée."


def reception_partielle(ctx):
    po = _po(ctx, "cimenterie", ["purchase", "done"])
    if not po:
        return False, "Il faut d'abord confirmer la commande."
    done = ctx.odoo.search_read(
        "stock.move",
        [("purchase_line_id.order_id", "=", po["id"]), ("product_id.default_code", "=", "CIM-50"),
         ("state", "=", "done"), ("location_dest_id.usage", "=", "internal")],
        ["quantity"],
    )
    received = sum(m["quantity"] for m in done)
    if received != 150:
        return False, f"{received:g} sacs reçus au lieu de 150."
    backorder = ctx.odoo.search_read(
        "stock.picking",
        [("purchase_id", "=", po["id"]), ("state", "not in", ["done", "cancel"]), ("backorder_id", "!=", False)],
        ["name"],
    )
    if not backorder:
        return False, "Le reliquat de 50 sacs n'est pas conservé (reliquat à créer à la validation)."
    return True, "150 sacs reçus, reliquat de 50 en attente."


def facture_fournisseur(ctx):
    po = _po(ctx, "cimenterie", ["purchase", "done"])
    if not po:
        return False, "Il faut d'abord confirmer la commande."
    bills = [b for b in _bills(ctx, po, "in_invoice") if b["state"] == "posted"]
    if not bills:
        return False, "Aucune facture fournisseur validée (comptabilisée) rattachée à la commande."
    if round(bills[0]["amount_untaxed"]) != 750_000:
        return False, f"La facture fait {bills[0]['amount_untaxed']:,.0f} F HT au lieu de 750 000 F HT (150 sacs reçus)."
    return True, f"Facture {bills[0]['name']} : 750 000 F HT."


def retour_fournisseur(ctx):
    po = _po(ctx, "cimenterie", ["purchase", "done"])
    if not po:
        return False, "Il faut d'abord confirmer la commande."
    returns = ctx.odoo.search_read(
        "stock.move",
        [("origin_returned_move_id.purchase_line_id.order_id", "=", po["id"]), ("state", "=", "done")],
        ["quantity"],
    )
    qty = sum(m["quantity"] for m in returns)
    if qty != 10:
        return False, f"{qty:g} sacs retournés au fournisseur au lieu de 10 (retour validé depuis la réception)."
    return True, "10 sacs retournés au fournisseur."


def avoir_fournisseur(ctx):
    po = _po(ctx, "cimenterie", ["purchase", "done"])
    if not po:
        return False, "Il faut d'abord confirmer la commande."
    bills = [b for b in _bills(ctx, po, "in_invoice") if b["state"] == "posted"]
    if not bills:
        return False, "Il faut d'abord une facture fournisseur validée."
    refunds = ctx.odoo.search_read(
        "account.move",
        [("move_type", "=", "in_refund"), ("state", "=", "posted"), ("reversed_entry_id", "in", [b["id"] for b in bills])],
        ["amount_untaxed"],
    )
    if not refunds:
        return False, "Aucun avoir fournisseur validé rattaché à la facture (bouton « Avoir » sur la facture)."
    total = round(sum(r["amount_untaxed"] for r in refunds))
    if total != 50_000:
        return False, f"L'avoir fait {total:,.0f} F HT au lieu de 50 000 F HT (10 sacs)."
    return True, "Avoir de 50 000 F HT rattaché à la facture."


def demande_annulee(ctx):
    po = _po(ctx, "ferronnerie")
    if not po:
        return False, "La demande de prix de la Ferronnerie a été supprimée : il fallait l'annuler."
    if po["state"] != "cancel":
        return False, "La demande de prix de la Ferronnerie n'est pas annulée."
    return True, "Demande annulée et conservée."


def garde_conservation(ctx):
    if not _po(ctx, "cimenterie") or not _po(ctx, "ferronnerie"):
        return False, "Une commande ou demande de prix a été supprimée."
    return True, "Aucune commande supprimée."


CHECKS = [
    ("commande", "Commande de ciment confirmée", commande_confirmee),
    ("reception", "Réception de 150 sacs avec reliquat de 50", reception_partielle),
    ("facture", "Facture fournisseur validée (150 sacs)", facture_fournisseur),
    ("retour", "10 sacs abîmés retournés au fournisseur", retour_fournisseur),
    ("avoir", "Avoir fournisseur de 10 sacs rattaché à la facture", avoir_fournisseur),
    ("annulation", "Demande de la Ferronnerie annulée, pas supprimée", demande_annulee),
    ("garde-conservation", "Aucune commande supprimée", garde_conservation),
]
