"""Correcteur du lab usine-int-2 (exécuté par l'API, hors du lab).

Ordre OF-2026-118 (100 cartons) : 1 135 000 FCFA enregistrés, 559 000 FCFA justes. Deux erreurs :
18 kg de parfum en trop (216 000 FCFA) et 24 heures de cuisson en trop (360 000 FCFA).
"""

import html
import re

ORDRE = "OF-2026-118"
SAVON = "Savon de ménage 24 x 400 g"
COUT_JUSTE = 5_590
RECETTE = {"Huile de palme raffinée": 6, "Soude caustique": 0.9, "Carton vide": 1}
SEP = r"[\s.,]?"
MONTANTS = {
    "parfum": rf"(?<!\d)(216{SEP}000|2{SEP}160)(?!\d)",
    "cuisson": rf"(?<!\d)(360{SEP}000|3{SEP}600)(?!\d)",
}


def _recette(ctx):
    """Quantité de chaque composant pour 1 carton, dans la nomenclature active du savon (en kg ou en unités)."""
    boms = ctx.odoo.search_read(
        "mrp.bom",
        [("product_tmpl_id.name", "=", SAVON), ("type", "=", "normal")],
        ["product_qty", "bom_line_ids"],
        order="sequence, id",
        limit=1,
    )
    if not boms:
        return {}
    lignes = ctx.odoo.search_read(
        "mrp.bom.line", [("id", "in", boms[0]["bom_line_ids"])], ["product_id", "product_qty", "product_uom_id"]
    )
    facteurs = {
        u["id"]: u["factor"]
        for u in ctx.odoo.search_read("uom.uom", [("id", "in", [x["product_uom_id"][0] for x in lignes])], ["factor"])
    }
    reference = _facteurs_articles(ctx, [x["product_id"][0] for x in lignes])
    quantites = {}
    for x in lignes:
        nom, facteur_article = reference[x["product_id"][0]]
        quantite = x["product_qty"] * facteurs[x["product_uom_id"][0]] / facteur_article
        quantites[nom] = quantites.get(nom, 0) + quantite / boms[0]["product_qty"]
    return quantites


def _facteurs_articles(ctx, ids):
    articles = ctx.odoo.search_read("product.product", [("id", "in", ids)], ["name", "uom_id"])
    unites = ctx.odoo.search_read("uom.uom", [("id", "in", [a["uom_id"][0] for a in articles])], ["factor"])
    facteur = {u["id"]: u["factor"] for u in unites}
    return {a["id"]: (a["name"], facteur[a["uom_id"][0]]) for a in articles}


def _minutes(ctx, ordre, poste):
    rows = ctx.odoo.search_read(
        "mrp.workorder",
        [("production_id.name", "=", ordre), ("workcenter_id.name", "=", poste)],
        ["duration"],
    )
    return round(sum(r["duration"] for r in rows))


def nomenclature(ctx):
    quantite = _recette(ctx).get("Parfum citronnelle", 0)
    if quantite == 0:
        return False, "Le parfum a disparu de la nomenclature : la recette du laboratoire en contient."
    if abs(quantite - 0.02) > 0.0005:
        return False, "Le prochain ordre ne suivra pas la recette : comparez-la à la feuille du laboratoire."
    return True, "La nomenclature suit la recette du laboratoire."


def temps(ctx):
    cuisson, decoupe = _minutes(ctx, ORDRE, "Cuisson"), _minutes(ctx, ORDRE, "Découpe")
    if abs(decoupe - 90) > 5:
        return False, "Le temps de découpe était juste : remettez-le comme le cahier du chef d'atelier."
    if abs(cuisson - 120) > 5:
        return False, "Un temps enregistré sur l'ordre ne correspond pas au cahier du chef d'atelier."
    return True, "Les temps de l'ordre sont ceux du cahier."


def cout(ctx):
    [article] = ctx.odoo.search_read("product.product", [("name", "=", SAVON)], ["standard_price"])
    valeur = article["standard_price"]
    if abs(valeur - COUT_JUSTE) <= 30:
        return True, f"Le coût de l'article est revenu à {valeur:.0f} FCFA."
    if valeur > 11_000:
        return False, "Le coût de la fiche article n'a pas bougé : corriger les causes ne recalcule pas ce coût."
    return False, "Le coût de la fiche article ne correspond pas à la recette, aux temps et aux tarifs actuels."


def stock_parfum(ctx):
    quants = ctx.odoo.search_read(
        "stock.quant",
        [("product_id.name", "=", "Parfum citronnelle"), ("location_id.usage", "=", "internal")],
        ["quantity"],
    )
    if abs(sum(q["quantity"] for q in quants) - 38) > 0.01:
        return False, "Le stock de parfum dans Odoo ne correspond pas au comptage du magasinier."
    return True, "38 kg de parfum dans Odoo comme en rayon."


def explication(ctx):
    [ordre] = ctx.odoo.search_read("mrp.production", [("name", "=", ORDRE)], ["id"])
    messages = ctx.odoo.search_read(
        "mail.message",
        [
            ("model", "=", "mrp.production"),
            ("res_id", "=", ordre["id"]),
            ("message_type", "in", ["comment", "email", "email_outgoing"]),
        ],
        ["body"],
    )
    texte = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", m["body"] or "")) for m in messages)
    if not texte.strip():
        return False, "Aucune explication écrite dans le fil de discussion de l'ordre OF-2026-118."
    manquants = [nom for nom, motif in MONTANTS.items() if not re.search(motif, texte)]
    if manquants:
        return False, "L'explication doit chiffrer en FCFA chaque erreur : quantité ou temps en trop, fois le tarif."
    return True, "Chaque erreur est expliquée et chiffrée."


def garde_recette(ctx):
    quantites = _recette(ctx)
    if any(abs(quantites.get(nom, 0) - attendu) > 0.001 for nom, attendu in RECETTE.items()):
        return False, "Une autre ligne de la recette a été modifiée : huile, soude et cartons étaient justes."
    return True, "Le reste de la recette est intact."


def garde_hausses(ctx):
    postes = ctx.odoo.search_read("mrp.workcenter", [("name", "in", ["Cuisson", "Découpe"])], ["name", "costs_hour"])
    if {p["name"]: round(p["costs_hour"]) for p in postes} != {"Cuisson": 15_000, "Découpe": 10_000}:
        return False, "Un tarif horaire a été modifié : la directrice les a confirmés."
    [huile] = ctx.odoo.search_read("product.product", [("name", "=", "Huile de palme raffinée")], ["standard_price"])
    if round(huile["standard_price"]) != 700:
        return False, "Le coût de l'huile a été modifié : la facture à 700 FCFA est exacte."
    return True, "Les hausses justifiées sont conservées."


def garde_reste(ctx):
    [savon] = ctx.odoo.search_read("product.product", [("name", "=", SAVON)], ["list_price", "qty_available"])
    [liquide] = ctx.odoo.search_read(
        "product.product", [("name", "=", "Savon liquide 5 L")], ["standard_price", "qty_available"]
    )
    if round(savon["list_price"]) != 7_500:
        return False, "Le prix de vente a été modifié : la directrice l'avait refusé."
    if round(savon["qty_available"]) != 100:
        return False, "Il doit rester 100 cartons de savon en stock : l'ordre a bien produit cette quantité."
    if (round(liquide["standard_price"]), round(liquide["qty_available"])) != (3_100, 60):
        return False, "Le savon liquide n'était pas concerné."
    if (_minutes(ctx, "OF-2026-097", "Cuisson"), _minutes(ctx, "OF-2026-097", "Découpe")) != (120, 90):
        return False, "L'ordre d'octobre était juste : il sert de référence."
    return True, "Prix de vente, stock de savon et ordre d'octobre sont intacts."


CHECKS = [
    ("nomenclature", "Nomenclature conforme à la recette", nomenclature),
    ("temps", "Temps réels sur l'ordre", temps),
    ("cout", "Coût de l'article à sa juste valeur", cout),
    ("stock-parfum", "Stock de parfum conforme au comptage", stock_parfum),
    ("explication", "Causes expliquées et chiffrées", explication),
    ("garde-recette", "Autres lignes de la recette intactes", garde_recette),
    ("garde-hausses", "Hausses justifiées conservées", garde_hausses),
    ("garde-reste", "Prix de vente et autres données intacts", garde_reste),
]
