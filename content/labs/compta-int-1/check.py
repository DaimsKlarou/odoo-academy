"""Correcteur du lab compta-int-1 (exécuté par l'API, hors du lab).

Résultat 2025 attendu : 58 000 000 (honoraires) - 9 600 000 (loyer) - 21 000 000 (salaires) - 300 000 (ménage)
- 6 000 000 (licence à 600) - 150 000 (perte de change) - 900 000 (dotation) = 20 050 000 FCFA.
"""

FIN = "2025-12-31"
EN_2025 = [("parent_state", "=", "posted"), ("date", ">=", "2025-01-01"), ("date", "<=", FIN)]


def _f(montant):
    return f"{montant:,} F".replace(",", " ")


def _solde(ctx, domaine):
    """Total (débit - crédit) des lignes comptabilisées de 2025 qui répondent au domaine."""
    lignes = ctx.odoo.search_read("account.move.line", [*EN_2025, *domaine], ["balance"])
    return round(sum(x["balance"] for x in lignes))


def _factures(ctx, fournisseur):
    return ctx.odoo.search_read(
        "account.move",
        [("partner_id.name", "=", fournisseur), ("move_type", "=", "in_invoice")],
        ["state", "payment_state", "amount_residual", "ref"],
        order="id",
    )


def immobilisation(ctx):
    fiches = ctx.odoo.search_read(
        "account.asset",
        [("state", "in", ["draft", "open", "paused", "close"]), ("account_asset_id.code", "=", "244200")],
        ["state", "original_value", "method", "method_number", "method_period"],
    )
    if not fiches:
        return False, "Aucune fiche d'immobilisation pour le serveur (compte 244200)."
    if len(fiches) > 1:
        return False, "Plusieurs fiches pour un seul serveur : il serait amorti plusieurs fois."
    fiche = fiches[0]
    if round(fiche["original_value"]) != 5_400_000:
        return False, "La valeur d'origine doit être le prix hors taxes du serveur."
    if fiche["method"] != "linear" or fiche["method_number"] * int(fiche["method_period"]) != 36:
        return False, "L'expert-comptable demande un amortissement linéaire sur 3 ans."
    if fiche["state"] == "draft":
        return False, "La fiche est encore un brouillon : aucune dotation n'est comptabilisée."
    return True, "Le serveur a sa fiche d'immobilisation, linéaire sur 3 ans."


def dotation(ctx):
    amortissement = -_solde(ctx, [("account_id.code", "=like", "284%")])
    charge = _solde(ctx, [("account_id.code", "=like", "681%")])
    if not amortissement and not charge:
        return False, "Aucune dotation comptabilisée en 2025 (comptes 284 et 681)."
    if amortissement != 900_000 or charge != 900_000:
        return False, (
            f"Dotation 2025 : {_f(charge)} en charge (681) et {_f(amortissement)} en amortissement (284), "
            "au lieu de 900 000 F. Vérifiez les comptes, le prorata et sa date de départ."
        )
    return True, "900 000 F de dotation pour 2025, en charge et au bilan."


def reglement(ctx):
    [facture] = _factures(ctx, "Nordlys Software")
    if facture["state"] != "posted" or round(facture["amount_residual"]):
        return False, "La facture de Nordlys Software n'est pas entièrement réglée."
    lignes = ctx.odoo.search_read(
        "account.move.line",
        [
            *EN_2025,
            ("partner_id.name", "=", "Nordlys Software"),
            ("account_id.account_type", "=", "liability_payable"),
            ("debit", ">", 0),
        ],
        ["debit", "date"],
    )
    if [round(x["debit"]) for x in lignes] != [6_150_000]:
        return False, "Le règlement ne vaut pas les 6 150 000 F débités par la banque : quel cours a été utilisé ?"
    if lignes[0]["date"] != "2025-11-20":
        return False, "Le règlement n'est pas daté du jour du virement."
    return True, "10 000 USD réglés pour 6 150 000 F, le 20 novembre 2025."


def change(ctx):
    perte = _solde(ctx, ["|", ("account_id.code", "=like", "676%"), ("account_id.code", "=like", "656%")])
    if perte != 150_000:
        return False, f"Perte de change 2025 : {_f(perte)}. Comparez la facture en francs et le débit de la banque."
    return True, "150 000 F de perte de change en 2025."


def doublon(ctx):
    factures = _factures(ctx, "Éclat Services")
    factures = [x for x in factures if x["state"] == "posted"]  # un brouillon de trop n'efface pas la trace
    if len(factures) < 2:
        return False, "Une des deux factures a été supprimée, annulée ou remise en brouillon : la trace est perdue."
    charge = _solde(ctx, [("account_id.code", "=like", "624%")])
    if charge != 300_000:
        return False, f"La charge de ménage 2025 est de {_f(charge)} au lieu de 300 000 F."
    if any(round(x["amount_residual"]) for x in factures):
        return False, "La facture en double paraît encore à payer : elle n'est pas soldée par sa correction."
    return True, "Une seule charge de ménage, plus rien à payer, et la trace est gardée."


def resultat(ctx):
    total = -_solde(ctx, [("account_id.internal_group", "in", ["income", "expense"])])
    if total != 20_050_000:
        return False, f"Le résultat 2025 est de {_f(total)} ; l'expert-comptable attend 20 050 000 F."
    return True, "Résultat 2025 : 20 050 000 F, comme attendu."


def _verrous(ctx):
    [societe] = ctx.odoo.search_read(
        "res.company", [("name", "=", "Baobab Ingénierie Conseil")], ["fiscalyear_lock_date", "hard_lock_date"]
    )
    return societe


def cloture(ctx):
    if _verrous(ctx)["fiscalyear_lock_date"] != FIN:
        return False, "On peut encore écrire sur 2025, ou la date de fermeture n'est pas la fin de l'exercice."
    return True, "L'exercice 2025 est fermé au 31 décembre."


def reversible(ctx):
    if _verrous(ctx)["hard_lock_date"]:
        return False, "Un verrou définitif a été posé : plus aucune correction ne sera possible."
    return True, "Aucun verrou irréversible."


def honoraires(ctx):
    ventes = -_solde(ctx, [("account_id.code", "=like", "706%")])
    loyer = _solde(ctx, [("account_id.code", "=", "622200")])
    if ventes != 58_000_000 or loyer != 9_600_000:
        return False, "Les honoraires ou le loyer de 2025 ont été modifiés : ils étaient justes."
    return True, "Honoraires et loyer intacts."


CHECKS = [
    ("immobilisation", "Fiche d'immobilisation du serveur", immobilisation),
    ("dotation", "Dotation 2025 de 900 000 F", dotation),
    ("reglement", "Facture en dollars réglée au montant débité", reglement),
    ("change", "Perte de change constatée", change),
    ("doublon", "Facture en double corrigée avec sa trace", doublon),
    ("resultat", "Résultat 2025 attendu", resultat),
    ("cloture", "Exercice 2025 fermé", cloture),
    ("garde-verrou", "Rien d'irréversible", reversible),
    ("garde-honoraires", "Honoraires et loyer intacts", honoraires),
]
