"""Correcteur du lab ventes-avances-int-2 (exécuté par l'API, hors du lab).

Le correcteur observe le résultat, pas le code : il crée un plan de contrôle (100 % du montant encaissé, par mois,
pour Nadia et Serge) et lit le rapport des commissions. Le plan a un nom fixe : il est réutilisé d'une correction à
l'autre. Attendu hors taxes : Nadia, novembre 1 000 000 + 500 000 ; Serge, décembre 2 000 000 et rien en novembre.
"""

from app.labs.odoo_client import OdooError

MODULE = "commission_encaissement"
PLAN = "Contrôle encaissement"
NADIA, SERGE = "nadia.toure", "serge.aboa"


class _Echec(Exception):
    """Une réponse claire pour l'apprenant, pas un incident du correcteur."""


def _montant(valeur):
    return f"{valeur:,.0f}".replace(",", " ")


def _plan(ctx):
    rows = ctx.odoo.search_read("ir.module.module", [("name", "=", MODULE)], ["state"])
    if not rows or rows[0]["state"] != "installed":
        raise _Echec("Le module n'est pas installé : cliquez sur « Appliquer ».")
    champ = ctx.odoo.call("sale.commission.plan.achievement", "fields_get", allfields=["type"])["type"]
    if "amount_collected" not in dict(champ["selection"]):
        raise _Echec("La base « amount_collected » n'existe pas dans les plans de commission.")
    plans = ctx.odoo.search_read("sale.commission.plan", [("name", "=", PLAN)], ["id", "state"])
    if plans:
        plan_id, etat = plans[0]["id"], plans[0]["state"]
    else:
        vendeurs = ctx.odoo.search_read("res.users", [("login", "in", [NADIA, SERGE])], ["id"])
        etat = "draft"
        plan_id = ctx.odoo.call(
            "sale.commission.plan",
            "create",
            vals_list=[
                {
                    "name": PLAN,
                    "type": "achieve",
                    "user_type": "person",
                    "periodicity": "month",
                    "date_from": "2026-01-01",
                    "date_to": "2026-12-31",
                    "achievement_ids": [[0, 0, {"type": "amount_collected", "rate": 1}]],
                    "user_ids": [[0, 0, {"user_id": v["id"]}] for v in vendeurs],
                }
            ],
        )[0]
    if etat == "draft":
        ctx.odoo.call("sale.commission.plan", "action_approve", ids=[plan_id])
    return plan_id


def _par_mois(ctx, plan_id, login):
    try:
        rows = ctx.odoo.search_read(
            "sale.commission.report",
            [("plan_id", "=", plan_id), ("user_id.login", "=", login)],
            ["achieved", "payment_date"],
        )
    except OdooError as exc:
        raise _Echec(f"Le rapport des commissions ne s'ouvre plus : {exc.message[:200]}") from exc
    mois = {}
    for r in rows:
        cle = str(r["payment_date"])[:7]
        mois[cle] = mois.get(cle, 0) + round(r["achieved"])
    return {k: v for k, v in mois.items() if v}


def _controle(fonction):
    """Transforme un échec prévu (ou un refus d'Odoo) en réponse lisible."""

    def lance(ctx):
        try:
            return fonction(ctx)
        except _Echec as exc:
            return False, str(exc)
        except OdooError as exc:
            return False, f"Odoo a répondu une erreur : {exc.message[:200]}"

    return lance


@_controle
def base_ajoutee(ctx):
    _plan(ctx)
    return True, "La base « Montant encaissé » est utilisable dans un plan."


@_controle
def paiements(ctx):
    total = sum(_par_mois(ctx, _plan(ctx), NADIA).values())
    if total == 0:
        return False, "Aucun montant encaissé pour Nadia, qui a pourtant reçu deux paiements."
    if total in (2_000_000, 2_090_000, 2_360_000):
        return False, f"{_montant(total)} FCFA pour Nadia : l'avoir de 500 000 FCFA a été compté comme un paiement."
    if total >= 6_000_000:
        return False, f"{_montant(total)} FCFA pour Nadia : la facture impayée est comptée."
    return True, "Seuls les paiements comptent : ni l'impayé, ni l'avoir."


@_controle
def prorata(ctx):
    total = sum(_par_mois(ctx, _plan(ctx), NADIA).values())
    if total == 1_770_000:
        return False, "1 770 000 FCFA pour Nadia : c'est le montant toutes taxes comprises."
    if abs(total - 1_500_000) > 2:
        return False, f"{_montant(total)} FCFA hors taxes pour Nadia au lieu de 1 500 000 (une facture et demie)."
    return True, "1 500 000 FCFA hors taxes pour Nadia : une facture entière et la moitié d'une autre."


@_controle
def mois_du_paiement(ctx):
    mois = _par_mois(ctx, _plan(ctx), SERGE)
    if "2026-11" in mois:
        return False, "La vente de Serge tombe en novembre (date de la facture) : il a été payé en décembre."
    if abs(mois.get("2026-12", 0) - 2_000_000) > 2:
        return False, "Il manque 2 000 000 FCFA encaissés en décembre pour Serge."
    return True, "La vente de Serge compte en décembre, mois du paiement."


@_controle
def plan_natif(ctx):
    plan = ctx.odoo.search_read("sale.commission.plan", [("name", "=", "Facturé 3 %")], ["id", "state"])
    if not plan or plan[0]["state"] != "approved":
        return False, "Le plan « Facturé 3 % » doit rester approuvé."
    # Facturé en novembre, avoir déduit : Nadia 8 000 000, Serge 2 000 000, à 3 %.
    for login, attendu in ((NADIA, 240_000), (SERGE, 60_000)):
        trouve = _par_mois(ctx, plan[0]["id"], login).get("2026-11", 0)
        if abs(trouve - attendu) > 2:
            return False, f"Le plan « Facturé 3 % » donne {_montant(trouve)} FCFA au lieu de {_montant(attendu)}."
    return True, "Le plan « Facturé 3 % » donne toujours les mêmes montants."


CHECKS = [
    ("base", "Base « Montant encaissé » ajoutée", base_ajoutee),
    ("paiements", "Seuls les paiements comptent", paiements),
    ("prorata", "Montant hors taxes, au prorata", prorata),
    ("mois", "Commission au mois du paiement", mois_du_paiement),
    ("garde-natif", "Plan « Facturé 3 % » inchangé", plan_natif),
]
