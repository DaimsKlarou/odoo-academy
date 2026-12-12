"""Correcteur du lab api-rest-deb-1 (exécuté par l'API, hors du lab).

Compare l'état du lab au fichier d'export (data.json) : chaque commande présente une seule fois, avec le bon client
et les bonnes lignes, chaque client une seule fois (e-mail), et le catalogue inchangé. Toute façon d'importer par
l'API est acceptée ; seul le résultat compte, y compris après plusieurs exécutions du même import.
"""

import json
from collections import Counter
from pathlib import Path

DATA = json.loads(Path(__file__).with_name("data.json").read_text(encoding="utf-8"))
PRIX = {p["sku"]: p["prix"] for p in DATA["produits"]}
COMMANDES = DATA["commandes"]
ALL = {"active_test": False}


def _orders(odoo):
    return odoo.search_read(
        "sale.order",
        [("client_order_ref", "like", "WEB-")],
        ["client_order_ref", "partner_id", "amount_untaxed", "order_line"],
    )


def commandes_une_fois(ctx):
    counts = Counter(o["client_order_ref"] for o in _orders(ctx.odoo))
    manquantes = [c["ref"] for c in COMMANDES if counts[c["ref"]] == 0]
    doublons = [ref for ref, n in counts.items() if n > 1]
    if doublons:
        return False, f"{len(doublons)} commande(s) existent en double (ex. {doublons[0]}) : l'import n'est pas rejouable."
    if manquantes:
        return False, f"{len(manquantes)} commande(s) sur {len(COMMANDES)} manquent encore (ex. {manquantes[0]})."
    return True, f"Les {len(COMMANDES)} commandes sont présentes, une seule fois chacune."


def clients_une_fois(ctx):
    emails = sorted({c["client"]["email"] for c in COMMANDES})
    rows = ctx.odoo.search_read("res.partner", [("email", "in", emails)], ["email"], context=ALL)
    counts = Counter(r["email"] for r in rows)
    doublons = [e for e in emails if counts[e] > 1]
    manquants = [e for e in emails if counts[e] == 0]
    if doublons:
        return False, f"{len(doublons)} client(s) existent en double : un client se retrouve par son e-mail."
    if manquants:
        return False, f"{len(manquants)} client(s) du fichier n'existent pas encore dans Odoo."
    return True, f"Les {len(emails)} clients existent une seule fois."


def contenu_exact(ctx):
    odoo = ctx.odoo
    orders = {o["client_order_ref"]: o for o in _orders(odoo) if o["client_order_ref"]}
    partners = {p["id"]: p["email"] for p in odoo.search_read("res.partner", [("email", "!=", False)], ["email"], context=ALL)}
    line_ids = [i for o in orders.values() for i in o["order_line"]]
    lines = odoo.search_read("sale.order.line", [("id", "in", line_ids)], ["order_id", "product_id", "product_uom_qty"])
    codes = {p["id"]: p["default_code"] for p in odoo.search_read("product.product", [("default_code", "!=", False)], ["default_code"])}
    by_order = {}
    for line in lines:
        by_order.setdefault(line["order_id"][0], Counter())[codes.get(line["product_id"][0])] += int(line["product_uom_qty"])
    erreurs = []
    for commande in COMMANDES:
        order = orders.get(commande["ref"])
        if not order:
            erreurs.append(commande["ref"])
            continue
        attendu = Counter()
        for ligne in commande["lignes"]:
            attendu[ligne["sku"]] += ligne["qte"]
        total = sum(PRIX[sku] * qte for sku, qte in attendu.items())
        if (
            partners.get(order["partner_id"][0]) != commande["client"]["email"]
            or by_order.get(order["id"]) != attendu
            or round(order["amount_untaxed"]) != total
        ):
            erreurs.append(commande["ref"])
    if erreurs:
        return False, f"{len(erreurs)} commande(s) absentes ou différentes du fichier (client, lignes ou montant), ex. {erreurs[0]}."
    return True, "Clients, lignes et montants de toutes les commandes correspondent au fichier."


def prix_inchanges(ctx):
    for sku, prix in PRIX.items():
        rows = ctx.odoo.search_read("product.product", [("default_code", "=", sku)], ["list_price"])
        if len(rows) != 1 or round(rows[0]["list_price"]) != prix:
            return False, f"Le catalogue a été modifié ({sku}) : les montants doivent suivre les prix d'Odoo, pas l'inverse."
    return True, "Le catalogue est inchangé."


CHECKS = [
    ("commandes", "40 commandes, chacune une seule fois", commandes_une_fois),
    ("clients", "Chaque client existe une seule fois", clients_une_fois),
    ("contenu", "Clients, lignes et montants conformes au fichier", contenu_exact),
    ("garde-prix", "Prix du catalogue inchangés", prix_inchanges),
]
