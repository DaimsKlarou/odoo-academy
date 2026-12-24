"""Correcteur du lab ventes-avances-deb-3 (exécuté par l'API, hors du lab).

Novembre 2026 : Adama 4 000 000 × 3 % = 120 000 ; Clarisse 4 000 000 sur 5 000 000, soit 80 % et 60 000 FCFA avec les
paliers d'origine ; Yves 12 kits × 2 000 = 24 000. Le correcteur lit le rapport des commissions, pas les réglages :
toute configuration qui donne les bons montants est acceptée.
"""

ATTENDUS = {"adama.sangare": 120_000, "clarisse.ndri": 60_000, "yves.tano": 24_000}


def _montant(valeur):
    return f"{valeur:,.0f}".replace(",", " ")


def _plans(ctx, login):
    return ctx.odoo.search_read(
        "sale.commission.plan",
        [("user_ids.user_id.login", "=", login)],
        ["name", "state", "periodicity", "type"],
    )


def _commission(ctx, login):
    approuves = [p for p in _plans(ctx, login) if p["state"] == "approved"]
    if not approuves:
        return False, "Aucun plan approuvé pour ce vendeur."
    if any(p["periodicity"] != "month" for p in approuves):
        return False, "Le plan doit être calculé chaque mois."
    rows = ctx.odoo.search_read(
        "sale.commission.report", [("user_id.login", "=", login)], ["commission", "payment_date"]
    )
    novembre = round(sum(r["commission"] for r in rows if str(r["payment_date"])[:7] == "2026-11"))
    if novembre != ATTENDUS[login]:
        attendu = _montant(ATTENDUS[login])
        return False, f"Le rapport donne {_montant(novembre)} FCFA pour novembre au lieu de {attendu}."
    return True, f"{_montant(novembre)} FCFA pour novembre."


def adama(ctx):
    return _commission(ctx, "adama.sangare")


def clarisse(ctx):
    ok, detail = _commission(ctx, "clarisse.ndri")
    if ok and not any(p["type"] == "target" and p["state"] == "approved" for p in _plans(ctx, "clarisse.ndri")):
        return False, "Le plan de Clarisse doit rester basé sur des objectifs."
    return ok, detail


def yves(ctx):
    return _commission(ctx, "yves.tano")


def objectif(ctx):
    rows = ctx.odoo.search_read(
        "sale.commission.plan.target",
        [("plan_id.user_ids.user_id.login", "=", "clarisse.ndri"), ("plan_id.state", "!=", "cancel")],
        ["amount"],
    )
    if len(rows) != 12:
        return False, "Le plan de Clarisse doit avoir douze objectifs mensuels, sans plan en double."
    faux = sum(round(r["amount"]) != 5_000_000 for r in rows)
    if faux:
        return False, f"{faux} mois n'ont pas un objectif de 5 000 000 FCFA."
    return True, "Douze objectifs mensuels de 5 000 000 FCFA."


def factures(ctx):
    rows = ctx.odoo.search_read(
        "account.move", [("move_type", "=", "out_invoice"), ("state", "=", "posted")], ["amount_untaxed"]
    )
    if len(rows) != 5 or round(sum(r["amount_untaxed"] for r in rows)) != 10_700_000:
        return False, "Les factures de novembre ont été modifiées : on corrige le plan, pas les ventes."
    return True, "Les factures de novembre sont intactes."


CHECKS = [
    ("adama", "Commission d'Adama : 3 % du facturé", adama),
    ("objectifs", "Objectifs mensuels de Clarisse", objectif),
    ("clarisse", "Commission de Clarisse sur objectif", clarisse),
    ("yves", "Commission d'Yves par kit solaire", yves),
    ("garde-factures", "Factures de novembre intactes", factures),
]
