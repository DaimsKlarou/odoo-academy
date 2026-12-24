"""Correcteur du lab assurance-int-3 (exécuté par l'API, hors du lab).

Situation au 30/11/2026. Retards : AU-1101 18 j (appel), HA-1102 41 j (suspendre), AU-1103 81 j avec mise en demeure
(résilier), AU-1104 86 j mais payée (rapprocher), HA-1105 36 j (suspendre), HA-1106 76 j sans mise en demeure
(suspendre), SA-1107 56 j avec accord d'échelonnement (ne rien faire), VI-1108 assurance vie (ne rien faire).
"""

PRIMES = {
    "AU-1101": 180_000,
    "HA-1102": 96_000,
    "AU-1103": 420_000,
    "AU-1104": 150_000,
    "HA-1105": 150_000,
    "HA-1106": 210_000,
    "SA-1107": 260_000,
    "VI-1108": 60_000,
}
SUSPENDRE = {"HA-1102", "HA-1105", "HA-1106"}
RESILIER = "AU-1103"
MAINTENIR = ("AU-1101", "AU-1104", "SA-1107", "VI-1108")
TOUT = {"context": {"active_test": False}}


def _polices(ctx):
    champs = ["x_name", "x_etat", "x_date_resiliation", "x_motif_resiliation", "x_abonnement_id"]
    return {p["x_name"]: p for p in ctx.odoo.search_read("x_police", [], champs, **TOUT)}


def _factures(ctx):
    rows = ctx.odoo.search_read(
        "account.move",
        [("move_type", "=", "out_invoice"), ("ref", "in", list(PRIMES)), ("state", "=", "posted")],
        ["ref", "amount_total", "amount_residual", "partner_id"],
        order="id",
    )
    factures = {}
    for row in rows:
        factures.setdefault(row["ref"], row)
    return factures


def paiement(ctx):
    factures = _factures(ctx)
    payee, autre = factures.get("AU-1104"), factures.get("HA-1105")
    if not payee or not autre:
        return False, "Une facture de prime d'Aimé Tanoh a disparu."
    if round(autre["amount_residual"]) != 150_000:
        return False, "Le paiement n'est pas sur la bonne facture : lisez ce que le client a voulu payer."
    if round(payee["amount_residual"]):
        return False, "Un paiement reçu attend toujours d'être rattaché à sa facture."
    return True, "Le paiement reçu est rattaché à la police qu'il désigne."


def relance(ctx):
    facture = _factures(ctx).get("AU-1101")
    if not facture:
        return False, "La facture la plus récente a disparu."
    activites = ctx.odoo.search_read(
        "mail.activity",
        [
            "|",
            "&",
            ("res_model", "=", "account.move"),
            ("res_id", "=", facture["id"]),
            "&",
            ("res_model", "=", "res.partner"),
            ("res_id", "=", facture["partner_id"][0]),
        ],
        ["date_deadline", "activity_type_id"],
        **TOUT,
    )
    if not activites:
        return False, "Aucune activité n'est planifiée pour la prime en retard de moins de 31 jours."
    appels = ctx.odoo.search_read(
        "ir.model.data", [("module", "=", "mail"), ("name", "=", "mail_activity_data_call")], ["res_id"]
    )
    types = {a["res_id"] for a in appels}
    if not any(a["activity_type_id"] and a["activity_type_id"][0] in types for a in activites):
        return False, "L'activité planifiée n'est pas un appel."
    if not any(a["date_deadline"] == "2026-12-04" for a in activites):
        return False, "L'appel n'est pas planifié à la date demandée dans le ticket."
    return True, "L'appel de relance est planifié pour le 4 décembre 2026."


def suspension(ctx):
    polices = _polices(ctx)
    faites = {n for n in SUSPENDRE if polices.get(n, {}).get("x_etat") == "suspendue"}
    if any(polices.get(n, {}).get("x_etat") == "resiliee" for n in SUSPENDRE):
        return False, "Une police est résiliée sans remplir toutes les conditions : relisez la discussion de chacune."
    if faites != SUSPENDRE:
        return False, (
            f"{len(faites)} police(s) suspendue(s) sur les {len(SUSPENDRE)} attendues : "
            "recomptez les jours de retard, police par police."
        )
    if any(polices[n]["x_date_resiliation"] for n in SUSPENDRE):
        return False, "Une police seulement suspendue porte une date de résiliation."
    return True, "Les trois polices concernées sont suspendues."


def resiliation(ctx):
    police = _polices(ctx).get(RESILIER)
    if not police or police["x_etat"] != "resiliee":
        return False, "Aucune police remplissant toutes les conditions du point 4 n'est résiliée."
    if police["x_date_resiliation"] != "2026-11-30":
        return False, "La date de résiliation n'est pas celle de la situation arrêtée."
    if "impay" not in (police["x_motif_resiliation"] or "").lower():
        return False, "Le motif de résiliation demandé manque sur la police."
    return True, "La police est résiliée au 30 novembre 2026, avec son motif."


def abonnement(ctx):
    ordres = ctx.odoo.search_read("sale.order", [("client_order_ref", "=", RESILIER)], ["subscription_state"], limit=1)
    if not ordres:
        return False, "L'abonnement de la police résiliée a disparu ou a été annulé : il fallait le résilier."
    if ordres[0]["subscription_state"] != "6_churn":
        return False, "L'abonnement de la police résiliée n'est pas résilié : une prime serait encore facturée."
    return True, "La police résiliée ne sera plus facturée."


def en_vigueur(ctx):
    polices = _polices(ctx)
    touchees = [n for n in MAINTENIR if polices.get(n, {}).get("x_etat") != "vigueur"]
    if touchees:
        return False, (
            f"{len(touchees)} police(s) ont changé d'état alors que la procédure ne le permet pas : "
            "cherchez un paiement, un accord ou une procédure particulière."
        )
    return True, "Les polices à maintenir sont toujours en vigueur."


def abonnements_actifs(ctx):
    rows = ctx.odoo.search_read(
        "sale.order", [("client_order_ref", "in", ["AU-1101", "HA-1102"])], ["client_order_ref", "subscription_state"]
    )
    actifs = {r["client_order_ref"] for r in rows if r["subscription_state"] in ("3_progress", "4_paused")}
    if actifs != {"AU-1101", "HA-1102"}:
        return False, "L'abonnement d'une police non résiliée a été arrêté."
    return True, "Les autres abonnements continuent."


def comptes(ctx):
    factures = _factures(ctx)
    if {n: round(f["amount_total"]) for n, f in factures.items()} != PRIMES:
        return False, "Une facture de prime a été annulée ou modifiée : la comptabilité s'en charge."
    avoirs = ctx.odoo.search_read("account.move", [("move_type", "=", "out_refund"), ("state", "=", "posted")], ["id"])
    if avoirs:
        return False, "Un avoir a été émis alors que le ticket demande de ne pas en faire."
    recus = ctx.odoo.search_read(
        "account.payment",
        [("partner_type", "=", "customer"), ("state", "in", ["in_process", "paid"])],
        ["amount", "payment_type"],
    )
    if [(p["payment_type"], round(p["amount"])) for p in recus] != [("inbound", 150_000)]:
        return False, "Les encaissements ne correspondent plus à l'argent reçu : un seul paiement est arrivé."
    return True, "Factures et encaissements sont intacts."


CHECKS = [
    ("paiement", "Paiement reçu rattaché à la bonne police", paiement),
    ("relance", "Appel de relance planifié", relance),
    ("suspension", "Polices à suspendre", suspension),
    ("resiliation", "Police à résilier", resiliation),
    ("abonnement", "Facturation arrêtée pour la police résiliée", abonnement),
    ("garde-vigueur", "Polices à ne pas toucher", en_vigueur),
    ("garde-abonnement", "Autres abonnements en cours", abonnements_actifs),
    ("garde-comptes", "Factures et encaissements intacts", comptes),
]
