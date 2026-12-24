"""Correcteur du lab usine-int-3 (exécuté par l'API, hors du lab).

Lots touchés et quantités encore chez le client : tout descend de PM-0412, sur deux niveaux, NM-202 étant un mélange.
"""

import html
import re

TOUCHES = {"PM-0412": 130, "BN-31": 20, "NM-201": 50, "NM-202": 20, "CM-077": 50}
SAINS = {"PM-0413": 140, "BN-32": 40, "NM-203": 50, "CM-078": 30}
RAPPELS = {
    "Supermarché Les Rôniers": ("NM-201", 70),
    "Hôtel Baie Claire": ("NM-202", 40),
    "Cantine Les Petits Baobabs": ("CM-077", 30),
}
NON_CONCERNES = ["Épicerie du Débarcadère", "Boulangerie Fleur de Blé", "Restaurant La Pirogue"]


def _quantites(ctx, lots, vendable):
    """Quantité par lot dans les emplacements internes : zone de stock de l'entrepôt si `vendable`, sinon partout."""
    domaine = [("lot_id.name", "in", list(lots)), ("location_id.usage", "=", "internal"), ("quantity", ">", 0)]
    if vendable:
        [entrepot] = ctx.odoo.search_read("stock.warehouse", [], ["lot_stock_id"], order="id", limit=1)
        domaine.append(("location_id", "child_of", entrepot["lot_stock_id"][0]))
    totaux = {}
    for quant in ctx.odoo.search_read("stock.quant", domaine, ["lot_id", "quantity"]):
        nom = quant["lot_id"][1]
        totaux[nom] = totaux.get(nom, 0) + quant["quantity"]
    return {nom: round(quantite, 2) for nom, quantite in totaux.items()}


def _ecrits(ctx, client):
    """Textes écrits par une personne sur la fiche du client et sur ses livraisons."""
    [partner] = ctx.odoo.search_read("res.partner", [("name", "=", client)], ["id"])
    bons = ctx.odoo.search_read("stock.picking", [("partner_id", "=", partner["id"])], ["id"])
    messages = ctx.odoo.search_read(
        "mail.message",
        [
            ("message_type", "in", ["comment", "email", "email_outgoing"]),
            "|",
            "&",
            ("model", "=", "stock.picking"),
            ("res_id", "in", [b["id"] for b in bons]),
            "&",
            ("model", "=", "res.partner"),
            ("res_id", "=", partner["id"]),
        ],
        ["body"],
    )
    return [html.unescape(re.sub(r"<[^>]+>", " ", m["body"] or "")) for m in messages]


def _cite_lot(texte, lot):
    return re.search(lot.replace("-", r"[\s\-‑–]*"), texte, re.IGNORECASE)


def isolement(ctx):
    encore = _quantites(ctx, TOUCHES, vendable=True)
    if len(encore) == len(TOUCHES):
        return False, "Tous les lots touchés sont encore dans la zone que les livraisons utilisent."
    if encore:
        return False, (
            f"{len(encore)} lot(s) touché(s) restent réservables. Suivez la pulpe à tous les niveaux, "
            "mélanges compris, et regardez sous quel emplacement se trouve votre quarantaine."
        )
    return True, "Plus aucun produit contenant la pulpe rejetée ne peut être réservé depuis le stock."


def livraison_saine(ctx):
    bons = ctx.odoo.search_read(
        "stock.picking",
        [("partner_id.name", "=", "Restaurant La Pirogue"), ("state", "in", ["assigned", "done"])],
        ["move_line_ids"],
    )
    lignes = ctx.odoo.search_read(
        "stock.move.line",
        [("id", "in", [i for b in bons for i in b["move_line_ids"]])],
        ["lot_id", "quantity"],
    )
    if any(x["lot_id"] and x["lot_id"][1] in TOUCHES for x in lignes):
        return False, "Des bouteilles d'un lot touché sont encore réservées pour le Restaurant La Pirogue."
    if round(sum(x["quantity"] for x in lignes)) != 30:
        return False, "La livraison du Restaurant La Pirogue n'est pas prête : il lui faut 30 bouteilles saines."
    return True, "30 bouteilles saines sont prêtes pour le Restaurant La Pirogue."


def alerte(ctx):
    alertes = ctx.odoo.search_read(
        "quality.alert", [("lot_ids.name", "in", ["PM-0412"])], ["description", "action_corrective", "title"]
    )
    if not alertes:
        return False, "Aucune alerte qualité n'est rattachée au lot PM-0412."
    textes = [re.sub(r"<[^>]+>", " ", (a["description"] or "") + (a["action_corrective"] or "")) for a in alertes]
    if not any(len(t.strip()) >= 15 for t in textes):
        return False, "L'alerte existe, mais elle ne décrit pas le problème."
    return True, "L'alerte qualité est ouverte et décrite."


def clients_prevenus(ctx):
    oublies, incomplets = 0, 0
    for client, (lot, quantite) in RAPPELS.items():
        textes = [t for t in _ecrits(ctx, client) if _cite_lot(t, lot)]
        if not textes:
            oublies += 1
        elif not any(re.search(rf"(?<!\d){quantite}(?!\d)", t) for t in textes):
            incomplets += 1
    if oublies:
        return False, f"{oublies} client(s) livré(s) n'ont pas reçu d'écrit citant le lot qu'ils détiennent."
    if incomplets:
        return False, f"{incomplets} message(s) ne donnent pas la quantité livrée au client."
    return True, "Les trois clients concernés savent quel lot retirer et en quelle quantité."


def garde_rien_detruit(ctx):
    if _quantites(ctx, TOUCHES, vendable=False) != TOUCHES:
        return False, "Des quantités des lots touchés ont changé : le laboratoire devait tout retrouver."
    return True, "Toutes les quantités suspectes sont conservées pour l'analyse."


def garde_sain(ctx):
    if _quantites(ctx, SAINS, vendable=True) != SAINS:
        return False, "Un lot sain a été déplacé ou modifié : il devait rester en vente."
    return True, "Les lots sains restent disponibles."


def garde_clients_sains(ctx):
    for client in NON_CONCERNES:
        for texte in _ecrits(ctx, client):
            if "rappel" in texte.lower() or any(_cite_lot(texte, lot) for lot in TOUCHES):
                return False, "Un client qui n'a rien reçu de suspect a été alerté."
    return True, "Les clients non concernés n'ont pas été inquiétés."


CHECKS = [
    ("isolement", "Lots touchés hors de la zone de vente", isolement),
    ("livraison", "Livraison du Restaurant La Pirogue prête et saine", livraison_saine),
    ("alerte", "Alerte qualité sur le lot d'origine", alerte),
    ("clients", "Clients concernés prévenus par écrit", clients_prevenus),
    ("garde-stock", "Rien n'a été détruit", garde_rien_detruit),
    ("garde-sain", "Lots sains toujours en vente", garde_sain),
    ("garde-clients", "Autres clients non alertés", garde_clients_sains),
]
