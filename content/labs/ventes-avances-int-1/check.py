"""Correcteur du lab ventes-avances-int-1 (exécuté par l'API, hors du lab).

Avances restantes après les imputations : Maquis Chez Tantie 400 000 et Boucherie Centrale 250 000, soit 650 000 FCFA à
présenter en 419100. L'avoir de la Supérette Oasis (118 000) n'en fait pas partie.
"""

AVANCES = {"Maquis Chez Tantie": 400_000, "Boucherie Centrale": 250_000}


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


def _reclassement(ctx):
    """Montant net crédité en 419100 par client au 31/12/2026, et les écritures concernées."""
    lignes = ctx.odoo.search_read(
        "account.move.line",
        [
            ("account_id.code", "=", "419100"),
            ("parent_state", "=", "posted"),
            ("date", "=", "2026-12-31"),
            ("move_id.move_type", "=", "entry"),
        ],
        ["partner_id", "balance", "move_id"],
    )
    totaux = {}
    for ligne in lignes:
        nom = ligne["partner_id"][1] if ligne["partner_id"] else ""
        totaux[nom] = totaux.get(nom, 0) - round(ligne["balance"])
    return {k: v for k, v in totaux.items() if v}, sorted({x["move_id"][0] for x in lignes})


def poissonnerie(ctx):
    if _lignes_ouvertes(ctx, "Poissonnerie du Port"):
        return False, "Une facture et une avance du même montant sont toujours ouvertes : le solde nul cache un oubli."
    return True, "L'avance a réglé la facture : plus rien à relancer."


def clinique(ctx):
    ouvertes = _lignes_ouvertes(ctx, "Clinique du Lac")
    if any(x["amount_residual"] < 0 for x in ouvertes):
        return False, "L'avance de la Clinique du Lac n'est pas utilisée (ou pas entièrement)."
    lignes = ctx.odoo.search_read(
        "account.move.line",
        [("move_id", "in", [x["move_id"][0] for x in ouvertes]), ("display_type", "=", "product")],
        ["name"],
    )
    if len(ouvertes) != 1 or not lignes or "chambre froide" in (lignes[0]["name"] or "").lower():
        return False, "L'avance n'est pas sur la bonne facture : lisez le Mémo du paiement."
    if round(ouvertes[0]["amount_residual"]) != 885_000:
        return False, "La facture contestée a été modifiée : il ne fallait pas y toucher."
    return True, "L'avance a réglé la chambre froide n° 2, et la facture contestée est intacte."


def reclassement(ctx):
    totaux, ecritures = _reclassement(ctx)
    if not totaux:
        return False, "Aucune écriture comptabilisée au 31/12/2026 ne crédite le compte 419100."
    if "" in totaux:
        return False, "Une ligne en 419100 n'a pas de client : le détail par client est obligatoire."
    if totaux != AVANCES:
        return False, "Les montants en 419100 ne correspondent pas aux avances encore ouvertes, client par client."
    if len(ecritures) != 1:
        return False, "Le reclassement doit tenir en une seule écriture."
    creances = ctx.odoo.search_read(
        "account.move.line",
        [("move_id", "in", ecritures), ("account_id.account_type", "=", "asset_receivable")],
        ["partner_id", "balance"],
    )
    if {x["partner_id"][1]: round(x["balance"]) for x in creances if x["partner_id"]} != AVANCES:
        return False, "En face, le compte 411100 doit être débité du même montant, avec le même client."
    return True, "650 000 FCFA d'avances au passif, client par client."


def extourne(ctx):
    _, ecritures = _reclassement(ctx)
    if not ecritures:
        return False, "Il faut d'abord l'écriture de reclassement."
    rows = ctx.odoo.search_read(
        "account.move",
        [("reversed_entry_id", "in", ecritures), ("state", "!=", "cancel")],
        ["date", "state", "auto_post"],
    )
    if not rows:
        return False, "Aucune extourne rattachée à l'écriture de reclassement (bouton Extourner)."
    if len(rows) > 1 or rows[0]["date"] != "2027-01-01":
        return False, "Il faut une seule extourne, datée du 1er janvier 2027."
    if rows[0]["state"] != "posted" and rows[0]["auto_post"] == "no":
        return False, "L'extourne est un simple brouillon : comptabilisez-la ou programmez-la à sa date."
    return True, "Extourne prête pour le 1er janvier 2027."


def avances_ouvertes(ctx):
    for nom, montant in AVANCES.items():
        avances = [x for x in _lignes_ouvertes(ctx, nom) if x["payment_id"]]
        if round(sum(x["amount_residual"] for x in avances)) != -montant:
            return False, f"L'avance de {nom} n'est plus disponible : elle a été lettrée ou annulée."
    return True, "Les avances restent proposées sur les prochaines factures."


def avoir_superette(ctx):
    ouvertes = _lignes_ouvertes(ctx, "Supérette Oasis")
    if [round(x["amount_residual"]) for x in ouvertes] != [-118_000]:
        return False, "L'avoir de la Supérette Oasis a été touché : ce n'est pas une avance."
    return True, "L'avoir de la Supérette Oasis est intact."


CHECKS = [
    ("poissonnerie", "Relance injustifiée corrigée", poissonnerie),
    ("clinique", "Avance de la clinique sur la bonne facture", clinique),
    ("reclassement", "Avances au passif au 31/12/2026", reclassement),
    ("extourne", "Extourne au 1er janvier 2027", extourne),
    ("garde-avances", "Avances encore utilisables", avances_ouvertes),
    ("garde-avoir", "Avoir de la supérette intact", avoir_superette),
]
