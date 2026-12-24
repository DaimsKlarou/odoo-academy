"""Correcteur du lab abonnements-deb-1 (exécuté par l'API, hors du lab).

Aucun contrôle ne dépend de la date du jour : on lit les périodes inscrites sur les factures. Adresse IP du groupe
scolaire : du 01/12/2026 au 31/12/2030, soit 1 492 jours sur 1 826 (81,7 %) de 300 000 FCFA = 245 130 FCFA environ.
"""

ALIZE = "Cabinet Dentaire Alizé"
ECOLE = "Groupe Scolaire Les Flamboyants"
BELIER = "Restaurant Le Bélier Doré"
PERLE = "Boutique Perle Rose"
STUDIO = "Studio Photo Horizon"
TEMOINS = ("Auto-École du Carrefour", "Résidence Hôtelière Les Embruns")
MOTIF_DEPART = "déménagement hors zone"


def _fcfa(montant):
    return f"{montant:,.0f} FCFA".replace(",", " ")


def _abonnements(ctx, client):
    """Contrats du client (hors devis, hors ventes incitatives, hors commandes annulées)."""
    return ctx.odoo.search_read(
        "sale.order",
        [
            ("partner_id.name", "=", client),
            ("state", "=", "sale"),
            ("subscription_state", "in", ["3_progress", "4_paused", "5_renewed", "6_churn"]),
        ],
        ["subscription_state", "close_reason_id", "plan_id"],
    )


def _factures(ctx, client, type_piece="out_invoice"):
    return ctx.odoo.search_read(
        "account.move",
        [("partner_id.name", "=", client), ("move_type", "=", type_piece), ("state", "=", "posted")],
        ["invoice_date", "amount_total", "amount_residual", "reversed_entry_id"],
    )


def _lignes(ctx, client, produit):
    return ctx.odoo.search_read(
        "account.move.line",
        [
            ("move_id.partner_id.name", "=", client),
            ("move_id.move_type", "=", "out_invoice"),
            ("parent_state", "=", "posted"),
            ("product_id.name", "=", produit),
        ],
        ["price_subtotal", "deferred_start_date", "deferred_end_date"],
    )


def _plans_trimestriels(ctx):
    return ctx.odoo.search_read(
        "sale.subscription.plan",
        [("billing_period_value", "=", 3), ("billing_period_unit", "=", "month")],
        ["auto_close_limit"],
    )


def plan_trimestriel(ctx):
    plans = _plans_trimestriels(ctx)
    if not plans:
        return False, "Aucun plan récurrent ne facture tous les 3 mois."
    plans = [p for p in plans if p["auto_close_limit"] == 30]
    if not plans:
        return False, "Le plan au trimestre ne se résilie pas automatiquement après 30 jours."
    prix = ctx.odoo.search_read(
        "product.pricelist.item",
        [("plan_id", "in", [p["id"] for p in plans]), ("product_tmpl_id.name", "=", "Fibre 100 Mb/s")],
        ["fixed_price"],
    )
    if not prix:
        return False, "La Fibre 100 Mb/s n'a pas de prix pour le plan au trimestre."
    if not any(round(p["fixed_price"]) == 115_000 for p in prix):
        return False, "Le prix de la Fibre 100 Mb/s au trimestre n'est pas celui du ticket."
    return True, "Plan de 3 mois, résiliation après 30 jours, Fibre 100 Mb/s à 115 000 FCFA."


def abonnement_alize(ctx):
    contrats = [a for a in _abonnements(ctx, ALIZE) if a["subscription_state"] == "3_progress"]
    if not contrats:
        return False, "Le Cabinet Dentaire Alizé n'a pas d'abonnement en cours."
    if len(contrats) > 1:
        return False, "Le Cabinet Dentaire Alizé a plusieurs abonnements en cours : un seul suffit."
    plans = {p["id"] for p in _plans_trimestriels(ctx)}
    if not contrats[0]["plan_id"] or contrats[0]["plan_id"][0] not in plans:
        return False, "L'abonnement du Cabinet Dentaire Alizé ne suit pas le plan au trimestre."
    lignes = _lignes(ctx, ALIZE, "Fibre 100 Mb/s")
    if not lignes:
        return False, "Aucune facture comptabilisée de Fibre 100 Mb/s pour le Cabinet Dentaire Alizé."
    if len(lignes) > 1:
        return False, "Le Cabinet Dentaire Alizé a été facturé plusieurs fois : une seule période était demandée."
    [ligne] = lignes
    if str(ligne["deferred_start_date"]) != "2026-12-01":
        return False, "La période facturée au Cabinet Dentaire Alizé ne commence pas à la date demandée."
    if str(ligne["deferred_end_date"]) != "2027-02-28":
        return False, "La facture du Cabinet Dentaire Alizé ne couvre pas trois mois."
    if round(ligne["price_subtotal"]) != 115_000:
        return False, f"Facture de {_fcfa(ligne['price_subtotal'])} hors taxes : ce n'est pas le prix du trimestre."
    return True, "Abonnement en cours, premier trimestre facturé 115 000 FCFA hors taxes."


def prorata_ecole(ctx):
    lignes = _lignes(ctx, ECOLE, "Adresse IP fixe")
    if not lignes:
        return False, "Aucune facture comptabilisée d'adresse IP fixe pour le groupe scolaire."
    total = sum(x["price_subtotal"] for x in lignes)
    if len(lignes) > 1:
        return False, "L'adresse IP du groupe scolaire a été facturée plusieurs fois."
    if round(total) >= 300_000:
        return False, "Le groupe scolaire a payé cinq années pleines : seule la période restante est due."
    if str(lignes[0]["deferred_start_date"]) != "2026-12-01":
        return False, "La période facturée au groupe scolaire ne commence pas le jour de l'ajout de l'adresse."
    if not 243_000 <= total <= 247_000:
        return False, f"{_fcfa(total)} hors taxes : ce montant ne correspond pas à la période restante."
    return True, f"Période restante facturée : {_fcfa(total)} hors taxes."


def contrat_ecole(ctx):
    lignes = ctx.odoo.search_read(
        "sale.order.line",
        [
            ("order_id.partner_id.name", "=", ECOLE),
            ("order_id.subscription_state", "=", "3_progress"),
            ("product_id.name", "=", "Adresse IP fixe"),
        ],
        ["product_uom_qty", "price_subtotal"],
    )
    if not lignes:
        return False, "L'adresse IP fixe ne figure pas sur le contrat en cours du groupe scolaire."
    if sum(x["product_uom_qty"] for x in lignes) != 1:
        return False, "Le contrat du groupe scolaire doit compter une seule adresse IP fixe."
    if round(sum(x["price_subtotal"] for x in lignes)) != 300_000:
        return False, "Sur le contrat, l'adresse IP doit garder son prix normal pour les prochaines périodes."
    return True, "L'adresse IP est sur le contrat, au prix normal."


def _resilie(ctx, client, motif_ok, message_motif):
    contrats = _abonnements(ctx, client)
    if not contrats:
        return False, f"{client} : l'abonnement a disparu. Il fallait y mettre fin, pas le supprimer."
    if any(a["subscription_state"] != "6_churn" for a in contrats):
        return False, f"{client} : l'abonnement n'est pas résilié."
    if not all(a["close_reason_id"] and motif_ok(a["close_reason_id"]) for a in contrats):
        return False, message_motif
    return True, f"{client} : abonnement résilié avec le bon motif."


def impaye(ctx):
    motifs = ctx.odoo.search_read("sale.order.close.reason", [("is_protected", "=", True)], ["name"])
    impayes = {m["id"] for m in motifs if "impay" in m["name"].lower() or "unpaid" in m["name"].lower()}
    return _resilie(
        ctx, BELIER, lambda m: m[0] in impayes, "Le motif de résiliation du restaurant ne dit pas qu'il n'a pas payé."
    )


def depart(ctx):
    return _resilie(
        ctx,
        PERLE,
        lambda m: MOTIF_DEPART in m[1].lower(),
        "Le motif de la Boutique Perle Rose n'est pas « Déménagement hors zone ».",
    )


def avoir_decembre(ctx):
    decembre = [f for f in _factures(ctx, PERLE) if str(f["invoice_date"]) == "2026-12-01"]
    if not decembre:
        return False, "La facture de décembre n'est plus comptabilisée : elle doit rester et être annulée par un avoir."
    avoirs = _factures(ctx, PERLE, "out_refund")
    if not avoirs:
        return False, "Aucun avoir comptabilisé pour la Boutique Perle Rose."
    if any(not a["reversed_entry_id"] or a["reversed_entry_id"][0] != decembre[0]["id"] for a in avoirs):
        return False, "L'avoir de la Boutique Perle Rose n'est pas rattaché à la facture de décembre."
    if round(sum(a["amount_total"] for a in avoirs)) != round(decembre[0]["amount_total"]):
        return False, "L'avoir ne couvre pas exactement la facture de décembre."
    if round(decembre[0]["amount_residual"]):
        return False, "La facture de décembre reste ouverte : l'avoir ne la solde pas."
    return True, "Facture de décembre conservée et soldée par un avoir."


def studio_rouvert(ctx):
    contrats = _abonnements(ctx, STUDIO)
    if len(contrats) > 1:
        return False, "Le Studio Photo Horizon a deux abonnements : il fallait remettre le premier en service."
    if not contrats or contrats[0]["subscription_state"] != "3_progress":
        return False, "L'abonnement du Studio Photo Horizon n'est pas en cours."
    return True, "Studio Photo Horizon : abonnement d'origine de nouveau en cours."


def factures_dues(ctx):
    factures = _factures(ctx, BELIER)
    if len(factures) != 2 or any(round(f["amount_residual"]) != 29_500 for f in factures):
        return False, "Les deux factures du restaurant doivent rester comptabilisées et dues : 29 500 FCFA chacune."
    return True, "Les deux factures impayées du restaurant restent dues."


def portefeuille(ctx):
    for client in TEMOINS:
        contrats = _abonnements(ctx, client)
        if len(contrats) != 1 or contrats[0]["subscription_state"] != "3_progress":
            return False, f"{client} n'avait rien demandé : son abonnement doit rester en cours."
        if _factures(ctx, client, "out_refund"):
            return False, f"{client} a reçu un avoir par erreur."
    return True, "Les autres abonnés n'ont pas été touchés."


CHECKS = [
    ("plan", "Plan Trimestriel et prix de la Fibre 100", plan_trimestriel),
    ("abonnement", "Abonnement et facture du Cabinet Alizé", abonnement_alize),
    ("prorata", "Adresse IP facturée au prorata", prorata_ecole),
    ("contrat", "Adresse IP sur le contrat de l'école", contrat_ecole),
    ("impaye", "Restaurant résilié pour impayé", impaye),
    ("depart", "Boutique résiliée, nouveau motif", depart),
    ("avoir", "Facture de décembre annulée par un avoir", avoir_decembre),
    ("reouverture", "Studio Photo de nouveau en service", studio_rouvert),
    ("garde-factures", "Factures impayées conservées", factures_dues),
    ("garde-abonnes", "Autres abonnés intacts", portefeuille),
]
