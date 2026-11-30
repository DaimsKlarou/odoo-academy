"""Correcteur du lab compta-deb-1 (exécuté par l'API, hors du lab). Montants HT, TVA 18 %."""


def _moves(ctx, move_type, partner, extra=None):
    domain = [("move_type", "=", move_type), ("partner_id.name", "=", partner)]
    return ctx.odoo.search_read(
        "account.move",
        domain + (extra or []),
        ["id", "name", "state", "amount_untaxed", "amount_total", "payment_state"],
        order="id",
    )


def facture_vridi_validee(ctx):
    bills = [m for m in _moves(ctx, "in_invoice", "Cimenterie de Vridi") if round(m["amount_untaxed"]) == 400_000]
    if not bills:
        return False, "La facture fournisseur de 400 000 F HT de la Cimenterie de Vridi est introuvable."
    if not any(m["state"] == "posted" for m in bills):
        return False, "La facture de la Cimenterie de Vridi est encore en brouillon : il faut la valider."
    return True, "Facture de la Cimenterie de Vridi comptabilisée."


def facture_vridi_payee(ctx):
    bills = [m for m in _moves(ctx, "in_invoice", "Cimenterie de Vridi") if round(m["amount_untaxed"]) == 400_000]
    if not any(m["state"] == "posted" and m["payment_state"] in ("paid", "in_payment") for m in bills):
        return False, "La facture de la Cimenterie de Vridi n'est pas payée."
    return True, "Facture de la Cimenterie de Vridi payée."


def paiement_btp(ctx):
    invoices = [m for m in _moves(ctx, "out_invoice", "BTP Cocody SARL") if round(m["amount_untaxed"]) == 325_000]
    if not invoices:
        return False, "La facture de 325 000 F HT de BTP Cocody SARL est introuvable."
    if not any(m["state"] == "posted" and m["payment_state"] in ("paid", "in_payment") for m in invoices):
        return False, "La facture de BTP Cocody SARL apparaît toujours impayée."
    return True, "Paiement de BTP Cocody SARL enregistré."


def facture_erreur_annulee(ctx):
    wrong = [m for m in _moves(ctx, "out_invoice", "Quincaillerie Adjamé") if round(m["amount_untaxed"]) == 200_000]
    if not wrong:
        return False, "La facture émise par erreur à la Quincaillerie Adjamé n'existe plus : elle ne devait pas être supprimée."
    invoice = wrong[0]
    if invoice["state"] == "cancel":
        return True, f"Facture {invoice['name']} annulée (numéro conservé)."
    refunds = ctx.odoo.search_read(
        "account.move",
        [("move_type", "=", "out_refund"), ("state", "=", "posted"), ("reversed_entry_id", "=", invoice["id"])],
        ["amount_total"],
    )
    if sum(r["amount_total"] for r in refunds) + 0.5 >= invoice["amount_total"] and refunds:
        return True, f"Facture {invoice['name']} annulée par un avoir validé."
    return False, "La facture émise par erreur est toujours valable : annulez-la par un avoir (bouton « Avoir »)."


def avoir_fournisseur(ctx):
    bills = [m for m in _moves(ctx, "in_invoice", "Ferronnerie du Plateau") if round(m["amount_untaxed"]) == 180_000]
    if not bills:
        return False, "La facture d'achat de 180 000 F HT de la Ferronnerie du Plateau est introuvable."
    refunds = ctx.odoo.search_read(
        "account.move",
        [("move_type", "=", "in_refund"), ("state", "=", "posted"), ("reversed_entry_id", "in", [b["id"] for b in bills])],
        ["amount_untaxed"],
    )
    if not refunds:
        return False, "Aucun avoir fournisseur validé rattaché à la facture (bouton « Avoir » sur la facture d'achat)."
    total = round(sum(r["amount_untaxed"] for r in refunds))
    if total != 30_000:
        return False, f"L'avoir fait {total:,.0f} F HT au lieu de 30 000 F HT (10 barres à 3 000 F)."
    return True, "Avoir de 30 000 F HT rattaché à la facture d'achat."


def garde_factures_conservees(ctx):
    expected = {
        ("in_invoice", "Cimenterie de Vridi"): 1,
        ("out_invoice", "BTP Cocody SARL"): 1,
        ("out_invoice", "Quincaillerie Adjamé"): 1,
        ("in_invoice", "Ferronnerie du Plateau"): 1,
    }
    for (move_type, partner), count in expected.items():
        if len(_moves(ctx, move_type, partner)) < count:
            return False, f"Une pièce de {partner} a été supprimée : en comptabilité on corrige, on ne supprime pas."
    return True, "Toutes les pièces d'origine sont conservées."


CHECKS = [
    ("facture-vridi", "Facture de la Cimenterie de Vridi validée", facture_vridi_validee),
    ("paiement-vridi", "Facture de la Cimenterie de Vridi payée", facture_vridi_payee),
    ("paiement-btp", "Paiement de BTP Cocody enregistré", paiement_btp),
    ("annulation", "Facture émise par erreur annulée sans suppression", facture_erreur_annulee),
    ("avoir-fournisseur", "Avoir fournisseur de 30 000 F HT rattaché", avoir_fournisseur),
    ("garde-pieces", "Pièces comptables conservées", garde_factures_conservees),
]
