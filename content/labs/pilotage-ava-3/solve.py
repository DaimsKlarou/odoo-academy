"""Bonne correction de pilotage-ava-3 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

Les indicateurs sont recalculés à partir d'Odoo, après correction : ils prouvent les constantes de check.py.
"""

import re
import statistics

T2, T3 = ("2026-04-01", "2026-07-01"), ("2026-07-01", "2026-10-01")
EQUIPES = {"CAB": "Négoce", "CUI": "Négoce", "APP": "Négoce", "ECL": "Négoce", "TAB": "Atelier", "SER": "Services"}


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def _code(ligne):
    return re.search(r"\[(.+?)\]", ligne["product_id"][1])[1]


def nettoyer(odoo):
    vus, en_trop = set(), []
    for c in odoo.search_read(
        "sale.order", [("state", "=", "sale")], ["client_order_ref", "partner_id"], order="date_order, id"
    ):
        if "TEST" in c["partner_id"][1] or c["client_order_ref"] in vus:
            en_trop.append(c["id"])
        vus.add(c["client_order_ref"])
    odoo.call("sale.order", "action_cancel", ids=en_trop)
    equipes = {e["name"]: e["id"] for e in odoo.search_read("crm.team", [], ["name"])}
    sans = _ids(odoo, "sale.order", [("state", "=", "sale"), ("team_id", "=", False)])
    cibles = {}
    for x in odoo.search_read("sale.order.line", [("order_id", "in", sans)], ["order_id", "product_id"]):
        cibles.setdefault(EQUIPES[_code(x)[:3]], set()).add(x["order_id"][0])
    for nom, ids in cibles.items():
        odoo.call("sale.order", "write", ids=sorted(ids), vals={"team_id": equipes[nom]})
    lignes = _ids(odoo, "sale.order.line", [("state", "=", "sale"), ("purchase_price", "=", 1820000)])
    odoo.call("sale.order.line", "write", ids=lignes, vals={"purchase_price": 182000})


def _periode(champ, bornes):
    return [("state", "=", "sale"), (champ, ">=", bornes[0]), (champ, "<", bornes[1])]


def mesurer(odoo):
    ca, marge = {}, {}
    for nom, bornes in (("T2", T2), ("T3", T3)):
        rows = odoo.search_read("sale.report", _periode("date", bornes), ["price_subtotal", "margin"])
        ca[nom] = round(sum(r["price_subtotal"] for r in rows))
        marge[nom] = round(sum(r["margin"] for r in rows))
    commandes = odoo.search_read("sale.order", _periode("date_order", T3), ["amount_untaxed"])
    montants = [c["amount_untaxed"] for c in commandes]
    # Coûts d'achat avant et après le 1er juillet, lus dans les bons de commande ; offre du second fournisseur.
    prix = {}
    for x in odoo.search_read(
        "purchase.order.line", [("product_id", "!=", False)], ["product_id", "price_unit", "date_order", "state"]
    ):
        periode = "offre" if x["state"] == "draft" else "T2" if x["date_order"] < T3[0] else "T3"
        prix.setdefault(_code(x), {})[periode] = x["price_unit"]
    surcout = gain_a = gain_b = 0
    for x in odoo.search_read(
        "sale.order.line", _periode("order_id.date_order", T3), ["product_id", "product_uom_qty", "price_subtotal"]
    ):
        p = prix.get(_code(x), {})
        if p.get("T3", 0) > p.get("T2", 0):
            surcout += x["product_uom_qty"] * (p["T3"] - p["T2"])
            gain_a += 0.08 * x["price_subtotal"]
            gain_b += x["product_uom_qty"] * (p["T3"] - p["offre"])
    echues = 0
    for f in odoo.search_read(
        "account.move.line",
        [("account_id.account_type", "=", "asset_receivable"), ("parent_state", "=", "posted"),
         ("date", "<=", "2026-09-30"), ("date_maturity", "<=", "2026-09-30")],
        ["balance"],
    ):  # fmt: skip
        echues += f["balance"]
    # Un versement en avance sur l'échéance reste compté : factures et paiements jusqu'au 30 septembre.
    baisse = marge["T2"] - marge["T3"]
    r = {
        "ca2": ca["T2"], "ca3": ca["T3"], "t2": 100 * marge["T2"] / ca["T2"], "t3": 100 * marge["T3"] / ca["T3"],
        "baisse": baisse, "mediane": statistics.median(montants), "surcout": surcout, "part": 100 * surcout / baisse,
        "creances": echues, "A": gain_a, "B": gain_b,
    }  # fmt: skip
    print("INDICATEURS", {k: round(v, 2) for k, v in r.items()})
    return r


def _fcfa(valeur):
    return f"{round(valeur):,}".replace(",", " ") + " FCFA"


def _pct(valeur):
    return f"{valeur:.1f} %".replace(".", ",")


def rapport(r, option="B"):
    constats = "".join(
        f"<li>{x}</li>"
        for x in (
            f"CA HT T2 2026 : {_fcfa(r['ca2'])}",
            f"CA HT T3 2026 : {_fcfa(r['ca3'])}",
            f"Taux de marge T2 2026 : {_pct(r['t2'])}",
            f"Taux de marge T3 2026 : {_pct(r['t3'])}",
            f"Baisse de marge : {_fcfa(r['baisse'])}",
            f"Commande médiane T3 2026 : {_fcfa(r['mediane'])}",
            f"Surcoût d'achat T3 2026 : {_fcfa(r['surcout'])}",
            f"Part de la baisse expliquée : {_pct(r['part'])}",
            f"Créances échues au 30/09/2026 : {_fcfa(r['creances'])}",
        )
    )
    return f"""<h1>Rapport marge T3 2026</h1>
<h2>Question</h2><p>Pourquoi la marge du groupe baisse-t-elle au 3e trimestre, et que faut-il décider ?</p>
<h2>Données et limites</h2><p>Commandes confirmées hors taxes, d'avril à septembre 2026. Dix commandes en trop annulées,
quatre coûts et douze équipes corrigés. Les charges fixes ne sont pas dans la marge.</p>
<h2>Constats</h2><ul>{constats}</ul>
<h2>Cause</h2><p>Métaux du Levant a augmenté la famille Câbles et cuivre au 1er juillet, sans hausse de nos prix de
vente. L'atelier garde le même taux de marge.</p>
<h2>Recommandation</h2><p>Acheter la famille chez Tréfileries du Golfe, après un essai de qualité sur une première
livraison.</p>
<h2>Décision demandée</h2><p>Le comité autorise une première commande au second fournisseur avant fin octobre.</p>
<p>Option retenue : {option}</p><p>Gain trimestriel attendu : {_fcfa(r[option])}</p>"""


FICHE = """<p>Définition : marge des commandes confirmées, hors taxes, rapportée aux ventes</p>
<p>Formule : (ventes HT - coût des articles vendus) / ventes HT</p>
<p>Source : Ventes, Analyse, Ventes</p><p>Fréquence : chaque mois, le 5</p>
<p>Seuil : alerte sous 27 %</p><p>Responsable : Nathalie Essoh</p>"""

TACHES = [
    ("Négocier la première commande de câbles", "firmin.lohourignon", "2026-10-16",
     "hausse du cuivre au 1er juillet, non répercutée", "coût du câble 3G2,5 à 35 000 FCFA"),
    ("Réviser les prix de vente du cuivre à chaque hausse", "firmin.lohourignon", "2026-10-30",
     "aucune règle de révision des prix", "taux de marge des câbles au-dessus de 22 %"),
    ("Contrôler les saisies chaque semaine", "nathalie.essoh", "2026-11-13",
     "doublons et coûts mal tapés, jamais relus", "0 référence client en double"),
    ("Relancer les créances échues", "nathalie.essoh", "2026-10-09",
     "relances faites au hasard des disponibilités", "créances échues sous 5 000 000 FCFA"),
]  # fmt: skip


def rediger(odoo, corps, fiche=FICHE, taches=TACHES):
    for nom, body in (("Rapport marge T3 2026", corps), ("Fiche indicateur : Taux de marge brute", fiche)):
        odoo.call(
            "knowledge.article", "create", vals_list=[{"name": nom, "body": body, "internal_permission": "write"}]
        )
    projet = odoo.call("project.project", "create", vals_list=[{"name": "Plan d'action T4 2026"}])
    for nom, login, jour, cause, indicateur in taches:
        [responsable] = _ids(odoo, "res.users", [("login", "=", login)])
        odoo.call(
            "project.task",
            "create",
            vals_list=[
                {
                    "name": nom,
                    "project_id": projet[0],
                    "user_ids": [[6, 0, [responsable]]],
                    "date_deadline": f"{jour} 17:00:00",
                    "description": f"<p>Cause : {cause}</p><p>Indicateur : {indicateur}</p>",
                }
            ],
        )


def solve(odoo):
    nettoyer(odoo)
    rediger(odoo, rapport(mesurer(odoo)))
