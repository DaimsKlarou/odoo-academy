"""Correcteur du lab transit-int-2 (exécuté par l'API, hors du lab).

Octobre, 24 000 kg de grès et 1 000 kg de mitigeurs, achat 6 000 000 et 4 000 000 FCFA.
Fret 2 500 000 et manutention 500 000 (hors TVA) au poids, droits 1 500 000 à la valeur :
grès 2 400 000 + 480 000 + 900 000 = 3 780 000 ; mitigeurs 100 000 + 20 000 + 600 000 = 720 000.
Coût moyen du grès : (400 x 8 610 + 1 200 x 8 150) / 1 600 = 8 265 ; livré à 7 940, soit 600 x 325 = 195 000 FCFA.
"""

import re

GRES = "Grès cérame 60 x 60"
MITIGEUR = "Mitigeur de lavabo"
OCTOBRE = "CMGU7702416"
SEPTEMBRE = "CMGU7701830"
PART_OCTOBRE = {GRES: 3_780_000, MITIGEUR: 720_000}
PART_SEPTEMBRE = {GRES: 1_284_000, MITIGEUR: 360_000}
TOTAL_FAUX = 6_520_000
COUT = {GRES: 8_265, MITIGEUR: 23_600}
MANQUE = 195_000
CLES = {
    "Fret maritime": "by_weight",
    "Manutention au port": "by_weight",
    "Droits de douane": "by_current_cost_price",
}


def _nombres(texte):
    """Nombres d'un texte, quels que soient les séparateurs de milliers (« 8 265,00 » donne 8265)."""
    texte = re.sub(r"<[^>]+>|&nbsp;", " ", texte or "")
    texte = re.sub(r"(?<=\d)[\s.,'](?=\d{3}(?!\d))", "", texte)
    return set(re.findall(r"\d+", re.sub(r"(?<=\d)[.,]0{1,2}(?!\d)", "", texte)))


def _reception(ctx, conteneur):
    lignes = ctx.odoo.search_read("stock.picking", [("origin", "like", conteneur)], ["name"])
    return lignes[0]["id"] if lignes else 0


def _parts(ctx, conteneur):
    """Coûts d'approche validés d'un arrivage, additionnés par article."""
    lignes = ctx.odoo.search_read(
        "stock.valuation.adjustment.lines",
        [("cost_id.state", "=", "done"), ("move_id.picking_id", "=", _reception(ctx, conteneur))],
        ["product_id", "additional_landed_cost"],
    )
    noms = {x["id"]: x["name"] for x in ctx.odoo.search_read("product.product", [("name", "in", list(COUT))], ["name"])}
    totaux = dict.fromkeys(COUT, 0)
    for x in lignes:
        nom = noms.get(x["product_id"][0])
        if nom:
            totaux[nom] += x["additional_landed_cost"]
    return totaux


def _proche(trouve, attendu, marge=5):
    return all(abs(trouve[nom] - attendu[nom]) <= marge for nom in attendu)


def total(ctx):
    trouve = round(sum(_parts(ctx, OCTOBRE).values()))
    attendu = sum(PART_OCTOBRE.values())
    if abs(trouve - attendu) <= 5:
        return True, "Les frais d'octobre entrent dans les coûts pour 4 500 000 FCFA."
    if trouve == TOTAL_FAUX:
        return False, "Le total des frais d'octobre n'a pas changé : comparez-le aux factures des prestataires."
    if trouve > attendu:
        return False, "Les coûts d'octobre contiennent encore une somme récupérable, ou un frais en double."
    return False, "Il manque un frais dans les coûts d'octobre : toutes les factures du conteneur y sont-elles ?"


def partage(ctx):
    trouve = _parts(ctx, OCTOBRE)
    if _proche(trouve, PART_OCTOBRE):
        return True, "Chaque article porte sa juste part."
    if abs(sum(trouve.values()) - sum(PART_OCTOBRE.values())) > 5:
        return False, "Le partage ne peut pas être juste tant que le total des frais d'octobre ne l'est pas."
    return False, (
        "Le total est juste, pas le partage entre le grès et les mitigeurs. Relisez la règle du client pour chaque "
        "nature de frais, et la valeur sur laquelle les droits ont été partagés."
    )


def cout(ctx):
    articles = ctx.odoo.search_read("product.product", [("name", "in", list(COUT))], ["name", "standard_price"])
    trouve = {x["name"]: x["standard_price"] for x in articles}
    if set(trouve) != set(COUT) or not _proche(trouve, COUT, 1):
        return False, "Le coût actuel du grès ou des mitigeurs n'est pas encore celui que donnent les règles du client."
    return True, "Grès à 8 265 FCFA le m², mitigeur à 23 600 FCFA."


def prochain(ctx):
    articles = ctx.odoo.search_read(
        "product.product", [("name", "in", list(CLES))], ["name", "landed_cost_ok", "split_method_landed_cost"]
    )
    if {x["name"] for x in articles if x["landed_cost_ok"]} != set(CLES):
        return False, "Un article de frais ne peut plus servir aux coûts d'approche du prochain conteneur."
    for x in articles:
        if x["split_method_landed_cost"] != CLES[x["name"]]:
            return False, f"Au prochain conteneur, « {x['name']} » sera encore partagé de la mauvaise façon."
    if ctx.odoo.search_count("product.product", [("name", "ilike", "TVA"), ("landed_cost_ok", "=", True)]):
        return False, "Au prochain conteneur, la TVA pourra encore être choisie comme coût d'approche."
    return True, "Les prochains arrivages partiront sur de bons réglages."


def note(ctx):
    messages = ctx.odoo.search_read(
        "mail.message",
        [
            ("model", "=", "stock.picking"),
            ("res_id", "=", _reception(ctx, OCTOBRE)),
            ("message_type", "=", "comment"),
        ],
        ["body"],
    )
    nombres = set().union(*(_nombres(m["body"]) for m in messages)) if messages else set()
    if not nombres:
        return False, "Aucune note chiffrée dans la discussion de la réception d'octobre."
    if str(COUT[GRES]) not in nombres:
        return False, "La note ne donne pas le coût juste d'un mètre carré de grès en stock."
    if str(MANQUE) not in nombres:
        return False, (
            "La somme qui manquait sur les 600 m² livrés n'est pas la bonne : comparez la valeur de cette livraison "
            "à ce qu'elle aurait dû être."
        )
    return True, "Note complète."


def garde_septembre(ctx):
    if not _proche(_parts(ctx, SEPTEMBRE), PART_SEPTEMBRE, 2):
        return False, "Les coûts de l'arrivage de septembre, qui étaient justes, ont changé."
    return True, "Arrivage de septembre intact."


def garde_factures(ctx):
    lignes = ctx.odoo.search_read(
        "account.move", [("move_type", "=", "in_invoice"), ("state", "=", "posted")], ["ref", "amount_total"]
    )
    attendu = {
        "CMG-09-24": 850_000,
        "LIQ-09-24": 1_638_120,
        "MQS-09-24": 200_600,
        "CMG-10-24": 2_500_000,
        "LIQ-10-24": 4_020_000,
        "MQS-10-24": 590_000,
    }
    trouve = {x["ref"]: round(x["amount_total"]) for x in lignes}
    if any(trouve.get(reference) != montant for reference, montant in attendu.items()):
        return False, "Une facture de prestataire, juste au départ, a été modifiée ou annulée."
    return True, "Factures des prestataires intactes."


def garde_manuel(ctx):
    # Odoo garde une ligne à zéro à la création d'un article : seule une valeur saisie compte.
    if ctx.odoo.search_count("product.value", ["|", ("move_id", "!=", False), ("value", "!=", 0)]):
        return False, "Un coût ou une valeur a été tapé à la main : l'expert-comptable du client le refuse."
    return True, "Aucun coût tapé à la main."


def garde_stock(ctx):
    articles = ctx.odoo.search_read("product.product", [("name", "in", list(COUT))], ["name", "qty_available"])
    if {x["name"]: round(x["qty_available"]) for x in articles} != {GRES: 1_000, MITIGEUR: 300}:
        return False, "Les quantités en stock ont changé : le problème ne porte que sur les coûts."
    return True, "Quantités en stock inchangées."


CHECKS = [
    ("total", "Frais d'octobre complets, sans TVA", total),
    ("partage", "Partage selon les règles du client", partage),
    ("cout", "Coût actuel des articles", cout),
    ("prochain", "Réglages du prochain arrivage", prochain),
    ("note", "Note au client", note),
    ("garde-septembre", "Arrivage de septembre intact", garde_septembre),
    ("garde-factures", "Factures intactes", garde_factures),
    ("garde-manuel", "Aucun coût tapé à la main", garde_manuel),
    ("garde-stock", "Quantités inchangées", garde_stock),
]
