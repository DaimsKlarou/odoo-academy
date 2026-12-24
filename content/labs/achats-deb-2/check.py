"""Correcteur du lab achats-deb-2 (exécuté par l'API, hors du lab).

Accord : 20 000 sacs à 850 FCFA HT. Commande : 4 000 sacs, soit 3 400 000 HT et 4 012 000 TTC. Acompte : 1 000 000.
Avoir : 200 sacs, soit 170 000 HT et 200 600 TTC. Reste à payer : 4 012 000 - 1 000 000 - 200 600 = 2 811 400 FCFA.
"""

FOURNISSEUR = "Sacherie du Comoé"
SAC = "Sac de jute"


def _fcfa(montant):
    return f"{montant:,.0f} FCFA".replace(",", " ")


def _pieces(ctx, sens, reference, champs):
    return ctx.odoo.search_read(
        "account.move",
        [
            ("partner_id.name", "=", FOURNISSEUR),
            ("move_type", "=", sens),
            ("state", "=", "posted"),
            ("ref", "ilike", reference),
        ],
        champs,
    )


def accord(ctx):
    accords = ctx.odoo.search_read(
        "purchase.requisition",
        [("vendor_id.name", "=", FOURNISSEUR), ("requisition_type", "=", "blanket_order")],
        ["state", "date_start", "date_end"],
    )
    if not accords:
        return False, "Aucun contrat-cadre enregistré avec la Sacherie du Comoé."
    actifs = [a for a in accords if a["state"] == "confirmed"]
    if not actifs:
        return False, "L'accord existe, mais il n'est pas en vigueur : regardez son statut."
    message = "Le contenu de l'accord ne correspond pas à la négociation."
    for a in actifs:
        lignes = ctx.odoo.search_read(
            "purchase.requisition.line",
            [("requisition_id", "=", a["id"]), ("product_id.name", "ilike", SAC)],
            ["product_qty", "price_unit"],
        )
        if not lignes:
            message = "L'accord ne porte pas sur les sacs de jute."
        elif round(lignes[0]["price_unit"]) != 850:
            message = "Le prix de l'accord n'est pas le prix négocié."
        elif round(sum(x["product_qty"] for x in lignes)) != 20_000:
            message = "La quantité de l'accord n'est pas celle de la campagne."
        elif (str(a["date_start"]), str(a["date_end"])) != ("2026-10-01", "2027-03-31"):
            message = "La période de validité de l'accord n'est pas celle qui a été négociée."
        else:
            return True, "Accord en vigueur : 20 000 sacs à 850 FCFA, du 1er octobre 2026 au 31 mars 2027."
    return False, message


def commande(ctx):
    lignes = ctx.odoo.search_read(
        "purchase.order.line",
        [
            ("order_id.partner_id.name", "=", FOURNISSEUR),
            ("order_id.state", "=", "purchase"),
            ("product_id.name", "ilike", SAC),
        ],
        ["order_id", "product_qty", "price_unit"],
    )
    if not lignes:
        return False, "Aucune commande confirmée de sacs de jute à la Sacherie du Comoé."
    liees = ctx.odoo.search_read(
        "purchase.order",
        [("id", "in", [x["order_id"][0] for x in lignes]), ("requisition_id", "!=", False)],
        ["id"],
    )
    ids = {o["id"] for o in liees}
    dans_accord = [x for x in lignes if x["order_id"][0] in ids]
    if not dans_accord:
        return False, "La commande n'est pas rattachée à l'accord : son avancement ne serait pas suivi."
    if round(sum(x["product_qty"] for x in dans_accord)) != 4_000:
        return False, "La quantité commandée dans l'accord n'est pas celle du premier appel."
    if any(round(x["price_unit"]) != 850 for x in dans_accord):
        return False, "La commande n'est pas au prix convenu."
    return True, "4 000 sacs commandés dans l'accord, au prix convenu."


def acompte(ctx):
    paiements = ctx.odoo.search_read(
        "account.payment",
        [
            ("partner_id.name", "=", FOURNISSEUR),
            ("payment_type", "=", "outbound"),
            ("state", "in", ("in_process", "paid")),
        ],
        ["amount", "move_id", "date"],
    )
    if not paiements:
        return False, "Aucun paiement confirmé vers la Sacherie du Comoé."
    total = sum(p["amount"] for p in paiements)
    if round(total) != 1_000_000:
        return False, f"Les paiements vers la Sacherie font {_fcfa(total)} : ce n'est pas le montant viré."
    if not all(p["move_id"] for p in paiements):
        return False, "Le paiement n'a pas d'écriture comptable."
    if any(str(p["date"]) != "2026-12-02" for p in paiements):
        return False, "La date du paiement n'est pas celle du virement."
    return True, "Acompte de 1 000 000 FCFA enregistré à sa date."


def facture(ctx):
    pieces = _pieces(ctx, "in_invoice", "SC-2026-118", ["amount_total", "invoice_date"])
    if not pieces:
        return False, "Aucune facture fournisseur comptabilisée avec la référence SC-2026-118."
    if len(pieces) > 1:
        return False, "La facture SC-2026-118 est comptabilisée plusieurs fois."
    if round(pieces[0]["amount_total"]) != 4_012_000:
        return False, f"La facture fait {_fcfa(pieces[0]['amount_total'])} : comparez-la à la commande."
    if str(pieces[0]["invoice_date"]) != "2026-12-10":
        return False, "La date de la facture n'est pas celle du document du fournisseur."
    liees = ctx.odoo.search_count(
        "account.move.line", [("move_id", "=", pieces[0]["id"]), ("purchase_line_id", "!=", False)]
    )
    if not liees:
        return False, "La facture n'est pas reliée à la commande : le contrôle commande / facture est impossible."
    return True, "Facture SC-2026-118 comptabilisée et reliée à la commande."


def avoir(ctx):
    pieces = _pieces(ctx, "in_refund", "AV-2026-031", ["amount_total", "invoice_date"])
    if not pieces:
        return False, "Aucun avoir fournisseur comptabilisé avec la référence AV-2026-031."
    if len(pieces) > 1:
        return False, "L'avoir AV-2026-031 est comptabilisé plusieurs fois."
    if round(pieces[0]["amount_total"]) != 200_600:
        return False, f"L'avoir fait {_fcfa(pieces[0]['amount_total'])} : il porte sur 200 sacs, au prix facturé."
    if str(pieces[0]["invoice_date"]) != "2026-12-14":
        return False, "La date de l'avoir n'est pas celle du document du fournisseur."
    return True, "Avoir de 200 600 FCFA toutes taxes comprises enregistré."


def reste(ctx):
    pieces = _pieces(ctx, "in_invoice", "SC-2026-118", ["amount_residual"])
    if not pieces:
        return False, "La facture SC-2026-118 n'est pas encore comptabilisée."
    solde = round(pieces[0]["amount_residual"])
    if solde != 2_811_400:
        return False, f"Reste affiché : {_fcfa(solde)}. L'acompte et l'avoir doivent tous deux y figurer."
    return True, "Reste à payer exact : 2 811 400 FCFA."


def litige(ctx):
    pieces = _pieces(ctx, "in_invoice", "SC-2026-090", ["amount_total", "amount_residual"])
    if len(pieces) != 1:
        return False, "La facture en litige SC-2026-090 doit rester comptabilisée, en un seul exemplaire."
    if round(pieces[0]["amount_residual"]) != 112_100 or round(pieces[0]["amount_total"]) != 112_100:
        return False, "La facture en litige SC-2026-090 a été réglée ou modifiée : elle devait rester ouverte."
    return True, "La facture en litige est intacte."


CHECKS = [
    ("accord", "Accord négocié en vigueur", accord),
    ("commande", "Premier appel de 4 000 sacs dans l'accord", commande),
    ("acompte", "Acompte versé enregistré", acompte),
    ("facture", "Facture SC-2026-118 reliée à la commande", facture),
    ("avoir", "Avoir des 200 sacs déchirés", avoir),
    ("reste", "Reste exact à payer", reste),
    ("garde-litige", "Facture en litige intacte", litige),
]
