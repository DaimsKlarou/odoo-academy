"""Correcteur du lab transit-deb-2 (exécuté par l'API, hors du lab).

Achat : 8 EUR = 5 247,66 FCFA le m², 20 EUR = 13 119,14 FCFA le lavabo. Frais par unité : fret au volume 750 et 9 000,
droits à la valeur 1 000 et 2 500, manutention au poids 400 et 400. Coûts attendus : 7 397,66 et 25 019,14 FCFA.
"""

import re
import unicodedata

FOURNISSEUR = "Cerámica Sol y Barro"
CARRELAGE = "Carrelage grès 60x60"
LAVABO = "Lavabo céramique"
ROBINET = "Robinet mélangeur"
FRAIS = ("Fret maritime", "Droits et taxes de douane", "Manutention portuaire")
TOTAL_FRAIS = 6_150_000
TVA = 2_100_000


def _argent(montant):
    return f"{montant:,.0f}".replace(",", " ")


def _simple(texte):
    texte = unicodedata.normalize("NFKD", str(texte or ""))
    return "".join(c for c in texte if not unicodedata.combining(c)).lower()


def _commandes(ctx):
    return ctx.odoo.search_read(
        "purchase.order",
        [("partner_id.name", "=", FOURNISSEUR), ("state", "=", "purchase")],
        ["name", "currency_id", "incoterm_id", "incoterm_location", "order_line"],
    )


def _produit(ctx, nom):
    lus = ctx.odoo.search_read(
        "product.product",
        [("name", "=", nom)],
        ["weight", "volume", "avg_cost", "qty_available", "cost_method", "list_price"],
    )
    return lus[0] if len(lus) == 1 else None


def commande(ctx):
    commandes = _commandes(ctx)
    if not commandes:
        return False, f"Aucune commande confirmée chez {FOURNISSEUR}."
    if any(c["currency_id"][1] != "EUR" for c in commandes):
        return False, "La commande doit être en euros, comme la facture du fournisseur."
    lignes = ctx.odoo.search_read(
        "purchase.order.line",
        [("order_id", "in", [c["id"] for c in commandes]), ("product_id", "!=", False)],
        ["product_id", "product_uom_qty", "price_subtotal"],
    )
    for nom, quantite, montant in ((CARRELAGE, 1200, 9600), (LAVABO, 300, 6000)):
        siennes = [x for x in lignes if nom in x["product_id"][1]]
        if round(sum(x["product_uom_qty"] for x in siennes), 2) != quantite:
            return False, f"{nom} : la quantité commandée n'est pas celle du message."
        if round(sum(x["price_subtotal"] for x in siennes), 2) != montant:
            return False, f"{nom} : le montant en euros n'est pas le bon, contrôlez le prix unitaire."
    return True, "Commande de 15 600 EUR confirmée."


def incoterm(ctx):
    commandes = _commandes(ctx)
    if not commandes:
        return False, "Pas encore de commande confirmée où lire l'incoterm."
    for lue in commandes:
        if not lue["incoterm_id"] or "FOB" not in lue["incoterm_id"][1]:
            return False, "L'incoterm du contrat ne se lit pas sur la commande."
        if not re.search(r"valenc", _simple(lue["incoterm_location"])):
            return False, "Un incoterm sans son lieu ne dit pas où passe le risque : complétez-le."
    return True, "FOB et son port sont sur la commande."


def fiche_lavabo(ctx):
    lavabo = _produit(ctx, LAVABO)
    if not lavabo:
        return False, "L'article Lavabo céramique est introuvable ou en double."
    if abs(lavabo["weight"] - 20) > 0.01:
        return False, "Le poids d'un lavabo n'est pas celui que donne la liste de colisage."
    if abs(lavabo["volume"] - 0.15) > 0.001:
        return False, "Le volume d'un lavabo n'est pas celui que donne la liste de colisage."
    return True, "Le lavabo pèse 20 kg et occupe 0,15 m³."


def receptions(ctx):
    ids = [c["id"] for c in _commandes(ctx)]
    lignes = ctx.odoo.search_read(
        "purchase.order.line", [("order_id", "in", ids)], ["product_id", "qty_received"]
    ) if ids else []  # fmt: skip
    for nom, quantite in ((CARRELAGE, 1200), (LAVABO, 300)):
        recu = sum(x["qty_received"] for x in lignes if x["product_id"] and nom in x["product_id"][1])
        if round(recu, 2) != quantite:
            return False, f"{nom} : {_argent(recu)} reçu(s) sur {_argent(quantite)}."
    return True, "Les deux conteneurs sont reçus en totalité."


def articles_frais(ctx):
    lus = ctx.odoo.search_read("product.product", [("name", "in", list(FRAIS))], ["name", "landed_cost_ok"])
    manquants = [f for f in FRAIS if not any(p["name"] == f and p["landed_cost_ok"] for p in lus)]
    if manquants:
        return False, f"Pas encore utilisable comme coût logistique : {', '.join(manquants)}."
    return True, "Les trois articles de frais sont utilisables comme coûts logistiques."


def _cout(ctx, nom, achat, frais):
    """Compare le coût unitaire moyen avec le coût d'achat augmenté des frais, à 2 FCFA près."""
    produit = _produit(ctx, nom)
    if not produit:
        return False, f"L'article {nom} est introuvable ou en double."
    if not produit["qty_available"]:
        return False, f"{nom} : rien en stock, il n'y a pas encore de coût à lire."
    ajoute = produit["avg_cost"] - achat
    if abs(ajoute - frais) <= 2:
        return True, f"{nom} : coût unitaire de {_argent(produit['avg_cost'])} FCFA, frais compris."
    if abs(ajoute) <= 2:
        return False, f"{nom} : le coût ne contient encore que le prix d'achat."
    valides = ctx.odoo.search_read("stock.landed.cost", [("state", "=", "done")], ["amount_total"])
    total = sum(x["amount_total"] for x in valides)
    if round(total) == TOTAL_FRAIS + TVA:
        return False, f"{nom} : la TVA récupérable est entrée dans le coût."
    if round(total) != TOTAL_FRAIS:
        return False, f"{nom} : {_argent(total)} FCFA de frais validés au total, ce n'est pas la somme attendue."
    conseil = "Revoyez la règle de partage de chaque frais, les poids et les volumes, et les réceptions choisies."
    if len(valides) > 1:
        conseil += " Avec plusieurs documents, le coût actuel d'un article contient déjà les frais validés avant."
    return False, (
        f"{nom} : le total des frais est bon, mais {_argent(ajoute)} FCFA par unité, ce n'est pas la bonne part. "
        + conseil
    )


def cout_carrelage(ctx):
    return _cout(ctx, CARRELAGE, 8 * 655.957, 2_150)


def cout_lavabo(ctx):
    return _cout(ctx, LAVABO, 20 * 655.957, 11_900)


def garde_robinet(ctx):
    robinet = _produit(ctx, ROBINET)
    if not robinet or round(robinet["qty_available"]) != 200 or abs(robinet["avg_cost"] - 9000) > 1:
        return False, "Le coût ou le stock des robinets a bougé : ils n'étaient pas dans ces conteneurs."
    return True, "Les robinets gardent leur stock et leur coût de 9 000 FCFA."


def garde_methode(ctx):
    for nom in (CARRELAGE, LAVABO, ROBINET):
        produit = _produit(ctx, nom)
        if not produit or produit["cost_method"] != "average":
            return False, f"{nom} : la méthode de coût doit rester au coût moyen."
    return True, "La méthode de coût n'a pas changé."


CHECKS = [
    ("commande", "Commande en euros", commande),
    ("incoterm", "Incoterm et lieu", incoterm),
    ("fiche", "Poids et volume du lavabo", fiche_lavabo),
    ("receptions", "Deux conteneurs reçus", receptions),
    ("frais", "Articles de frais prêts", articles_frais),
    ("carrelage", "Vrai coût du carrelage", cout_carrelage),
    ("lavabo", "Vrai coût du lavabo", cout_lavabo),
    ("garde-robinet", "Robinets non concernés", garde_robinet),
    ("garde-methode", "Méthode de coût inchangée", garde_methode),
]
