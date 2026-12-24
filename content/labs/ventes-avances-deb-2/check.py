"""Correcteur du lab ventes-avances-deb-2 (exécuté par l'API, hors du lab).

M. Assi : 300 000 versés, 236 000 utilisés, 64 000 rendus. Les Filaos : acompte de 600 000 FCFA HT. Hôtel Ébrié :
acompte de 590 000 FCFA TTC à annuler par un avoir, puis à rembourser.
"""

ACTIFS = ("in_process", "paid")


def _lignes_ouvertes(ctx, client):
    """Lignes comptabilisées et non lettrées du compte client (reste différent de zéro)."""
    return ctx.odoo.search_read(
        "account.move.line",
        [
            ("partner_id.name", "=", client),
            ("parent_state", "=", "posted"),
            ("account_id.account_type", "=", "asset_receivable"),
            ("amount_residual", "!=", 0),
        ],
        ["amount_residual", "payment_id", "move_id"],
    )


def _paiements(ctx, client, sens):
    return ctx.odoo.search_read(
        "account.payment",
        [("partner_id.name", "=", client), ("payment_type", "=", sens), ("state", "in", ACTIFS)],
        ["amount", "move_id", "journal_id"],
    )


def caisse_reglee(ctx):
    manque = []
    for sens, libelle in (("inbound", "entrants"), ("outbound", "sortants")):
        rows = ctx.odoo.search_read(
            "account.payment.method.line",
            [("journal_id.code", "=", "CSH1"), ("payment_type", "=", sens)],
            ["payment_account_id"],
        )
        if not rows or not all(r["payment_account_id"] for r in rows):
            manque.append(libelle)
    if manque:
        return False, f"Le journal Espèces n'a pas de compte en suspens pour les paiements {' et '.join(manque)}."
    return True, "La caisse a ses comptes en suspens, à l'entrée et à la sortie."


def avance_utilisee(ctx):
    recus = [p for p in _paiements(ctx, "Assi Yapo", "inbound") if round(p["amount"]) == 300_000]
    if not recus:
        return False, "Aucun encaissement confirmé de 300 000 FCFA pour M. Assi Yapo."
    if not recus[0]["move_id"]:
        return False, "L'encaissement n'a pas d'écriture comptable : réglez la caisse, puis reprenez le paiement."
    factures = ctx.odoo.search_read(
        "account.move",
        [("partner_id.name", "=", "Assi Yapo"), ("move_type", "=", "out_invoice"), ("state", "=", "posted")],
        ["amount_residual"],
    )
    if not factures:
        return False, "La facture de la porte n'est plus comptabilisée : elle devait seulement être réglée."
    if any(round(f["amount_residual"]) for f in factures):
        return False, "La facture de 236 000 FCFA n'est pas soldée par l'avance (Crédits en circulation, Ajouter)."
    return True, "L'avance a réglé la facture de 236 000 FCFA."


def reste_rendu(ctx):
    rendus = _paiements(ctx, "Assi Yapo", "outbound")
    total = round(sum(p["amount"] for p in rendus))
    if not rendus:
        return False, "Aucun remboursement confirmé pour M. Assi Yapo."
    if total != 64_000:
        return False, f"Remboursement de {total:,.0f} FCFA : il lui restait un autre montant.".replace(",", " ")
    if any("espèces" not in str(p["journal_id"]).lower() for p in rendus):
        return False, "Le remboursement de M. Assi Yapo doit sortir de la caisse Espèces."
    if _lignes_ouvertes(ctx, "Assi Yapo"):
        return False, "Des lignes restent ouvertes sur son compte : lettrez le remboursement avec le reste de l'avance."
    return True, "64 000 FCFA rendus, compte soldé et lettré."


def acompte_filaos(ctx):
    lignes = ctx.odoo.search_read(
        "account.move.line",
        [
            ("sale_line_ids.order_id.partner_id.name", "=", "Résidence Les Filaos"),
            ("sale_line_ids.is_downpayment", "=", True),
            ("move_id.move_type", "=", "out_invoice"),
            ("parent_state", "=", "posted"),
        ],
        ["price_subtotal"],
    )
    if not lignes:
        return False, "Aucune facture d'acompte comptabilisée et reliée à la commande des Filaos."
    total = round(sum(x["price_subtotal"] for x in lignes))
    if total != 600_000:
        return False, f"L'acompte fait {total:,.0f} FCFA hors taxes au lieu de 30 % de la commande.".replace(",", " ")
    return True, "Acompte de 600 000 FCFA hors taxes, relié à la commande."


def _avoirs_hotel(ctx):
    return ctx.odoo.search_read(
        "account.move",
        [
            ("partner_id.name", "=", "Hôtel Ébrié"),
            ("move_type", "=", "out_refund"),
            ("state", "=", "posted"),
            ("reversed_entry_id", "!=", False),
        ],
        ["amount_total", "amount_residual"],
    )


def avoir_hotel(ctx):
    avoirs = _avoirs_hotel(ctx)
    if not avoirs:
        return False, "Aucun avoir comptabilisé rattaché à la facture d'acompte de l'Hôtel Ébrié."
    if round(sum(a["amount_total"] for a in avoirs)) != 590_000:
        return False, "L'avoir doit annuler tout l'acompte : 590 000 FCFA toutes taxes comprises."
    return True, "Avoir de 590 000 FCFA rattaché à l'acompte."


def hotel_rembourse(ctx):
    total = round(sum(p["amount"] for p in _paiements(ctx, "Hôtel Ébrié", "outbound")))
    if total != 590_000:
        return False, "Le remboursement de 590 000 FCFA à l'Hôtel Ébrié n'est pas enregistré."
    if _lignes_ouvertes(ctx, "Hôtel Ébrié"):
        return False, "Le remboursement et l'avoir ne sont pas lettrés ensemble."
    return True, "Hôtel Ébrié remboursé, compte soldé."


def commande_annulee(ctx):
    rows = ctx.odoo.search_read("sale.order", [("partner_id.name", "=", "Hôtel Ébrié")], ["state"])
    if not rows:
        return False, "La commande de l'Hôtel Ébrié a été supprimée : il fallait l'annuler."
    if any(r["state"] != "cancel" for r in rows):
        return False, "La commande de l'Hôtel Ébrié n'est pas annulée."
    return True, "Commande annulée et conservée."


def acompte_conserve(ctx):
    rows = ctx.odoo.search_count(
        "account.move",
        [("partner_id.name", "=", "Hôtel Ébrié"), ("move_type", "=", "out_invoice"), ("state", "=", "posted")],
    )
    if rows != 1:
        return False, "La facture d'acompte de l'Hôtel Ébrié doit rester comptabilisée : c'est l'avoir qui l'annule."
    return True, "La facture d'acompte d'origine est conservée."


CHECKS = [
    ("caisse", "Comptes en suspens de la caisse", caisse_reglee),
    ("imputation", "Avance de M. Assi utilisée sur sa facture", avance_utilisee),
    ("reste", "Reste rendu, compte soldé", reste_rendu),
    ("acompte", "Acompte de 30 % des Filaos", acompte_filaos),
    ("avoir", "Avoir de l'acompte de l'hôtel", avoir_hotel),
    ("remboursement", "Hôtel Ébrié remboursé", hotel_rembourse),
    ("commande", "Commande de l'hôtel annulée", commande_annulee),
    ("garde-facture", "Facture d'acompte de l'hôtel conservée", acompte_conserve),
]
