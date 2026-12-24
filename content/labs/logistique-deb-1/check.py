"""Correcteur du lab logistique-deb-1 (exécuté par l'API, hors du lab).

Quatre documents à traiter au quai : 30 savons complets, 35 javels à reprendre à une autre commande, 112 lessives
reçues sur 120, 18 balais livrés sur 25. Deux écarts à signaler par écrit, aucun stock à corriger.
"""

import re

PORO, CLINIQUE, CANTINE = "Grossiste du Poro", "Clinique des Cocotiers", "Cantine du Banco"
LYCEE, SAVONNERIE = "Lycée Les Palmiers", "Savonnerie du Sud"
OUVERTS = ("confirmed", "waiting", "partially_available", "assigned")


def _transferts(ctx, tiers):
    return ctx.odoo.search_read(
        "stock.picking", [("partner_id.name", "=", tiers)], ["state", "carrier_tracking_ref", "name"]
    )


def _mouvements(ctx, tiers, produit):
    """(quantité faite, quantité encore attendue) pour un tiers et un article."""
    rows = ctx.odoo.search_read(
        "stock.move",
        [("picking_id.partner_id.name", "=", tiers), ("product_id.name", "=like", produit + "%")],
        ["state", "quantity", "product_uom_qty"],
    )
    fait = sum(r["quantity"] for r in rows if r["state"] == "done")
    attendu = sum(r["product_uom_qty"] for r in rows if r["state"] in OUVERTS)
    return round(fait), round(attendu)


def _signale(ctx, tiers, nombres):
    """Une note, un message ou une activité sur l'un des transferts du tiers cite l'un des chiffres de l'écart."""
    ids = [t["id"] for t in _transferts(ctx, tiers)]
    if not ids:
        return False
    textes = [
        m["body"] or ""
        for m in ctx.odoo.search_read(
            "mail.message",
            [("model", "=", "stock.picking"), ("res_id", "in", ids), ("message_type", "=", "comment")],
            ["body"],
        )
    ]
    for a in ctx.odoo.search_read(
        "mail.activity", [("res_model", "=", "stock.picking"), ("res_id", "in", ids)], ["summary", "note"]
    ):
        textes.append(f"{a['summary'] or ''} {a['note'] or ''}")
    for p in ctx.odoo.search_read("stock.picking", [("id", "in", ids)], ["note"]):
        textes.append(p["note"] or "")
    motif = re.compile(r"(?<!\d)(" + "|".join(nombres) + r")(?!\d)")
    return any(motif.search(re.sub(r"<[^>]*>", " ", t)) for t in textes)


def depart_poro(ctx):
    fait, _ = _mouvements(ctx, PORO, "Savon")
    if fait == 0:
        return False, "La commande du Grossiste du Poro n'est pas encore partie."
    if fait != 30:
        return False, f"{fait} cartons de savon livrés : la commande était complète, à 30."
    return True, "30 cartons de savon partis pour Korhogo."


def bordereau(ctx):
    refs = [(t["carrier_tracking_ref"] or "").upper().replace(" ", "") for t in _transferts(ctx, PORO)]
    if not any("KHG-0812" in r for r in refs):
        return False, "Le numéro du bordereau de car n'est pas dans la référence de suivi de la livraison."
    return True, "Bordereau KHG-0812 noté sur la livraison."


def javel_clinique(ctx):
    fait, _ = _mouvements(ctx, CLINIQUE, "Eau de javel")
    if fait == 0:
        return False, "La Clinique n'a encore rien reçu : regardez à qui les bidons sont réservés."
    if fait != 35:
        return False, f"{fait} bidons livrés à la Clinique : elle en attend 35 ce matin."
    return True, "La Clinique a reçu ses 35 bidons."


def lessive_recue(ctx):
    fait, attendu = _mouvements(ctx, SAVONNERIE, "Lessive")
    if fait == 0:
        return False, "La réception de la Savonnerie du Sud n'est pas validée."
    if fait != 112:
        return False, f"{fait} cartons reçus dans Odoo : ce n'est pas ce qui a été compté avec le chauffeur."
    if attendu != 8:
        return False, "Les cartons manquants ne sont plus attendus dans Odoo, alors qu'ils doivent encore arriver."
    return True, "112 cartons reçus, 8 encore attendus."


def balais_livres(ctx):
    fait, attendu = _mouvements(ctx, LYCEE, "Balai")
    if fait == 0:
        return False, "Le Lycée Les Palmiers n'a encore rien reçu."
    if fait != 18:
        return False, f"{fait} balais livrés dans Odoo : comparez avec ce qui a été trouvé dans le rayon."
    if attendu != 7:
        return False, "Le reste à livrer au lycée a disparu : il attend toujours ses autres balais."
    return True, "18 balais livrés, 7 à suivre."


def signaler_lessive(ctx):
    if not _signale(ctx, SAVONNERIE, ("112", "8")):
        return False, "Aucune trace écrite de l'écart, avec ses chiffres, sur la réception de lessive."
    return True, "L'écart de lessive est signalé sur le document."


def signaler_balais(ctx):
    if not _signale(ctx, LYCEE, ("18", "7")):
        return False, "Aucune trace écrite de l'écart, avec ses chiffres, sur la livraison du lycée."
    return True, "L'écart de balais est signalé sur le document."


def cantine_conservee(ctx):
    fait, attendu = _mouvements(ctx, CANTINE, "Eau de javel")
    if fait or attendu != 30:
        return False, "La commande de la Cantine du Banco doit rester ouverte, pour 30 bidons."
    return True, "La Cantine garde sa commande de 30 bidons."


def stock_non_corrige(ctx):
    corrections = ctx.odoo.search_count("stock.move", [("is_inventory", "=", True), ("state", "=", "done")])
    rebuts = ctx.odoo.search_count("stock.scrap", [("state", "=", "done")])
    if corrections or rebuts:
        return False, "Le stock a été corrigé, alors que la responsable veut d'abord faire recompter le rayon."
    return True, "Aucune correction de stock."


CHECKS = [
    ("korhogo", "Commande du Grossiste du Poro expédiée", depart_poro),
    ("bordereau", "Numéro du bordereau de car noté", bordereau),
    ("javel", "35 bidons livrés à la Clinique", javel_clinique),
    ("lessive", "Lessive comptée reçue, reste attendu", lessive_recue),
    ("balais", "Balais trouvés livrés, reste à suivre", balais_livres),
    ("ecart-lessive", "Écart de lessive signalé", signaler_lessive),
    ("ecart-balais", "Écart de balais signalé", signaler_balais),
    ("garde-cantine", "Commande de la Cantine conservée", cantine_conservee),
    ("garde-stock", "Aucune correction de stock", stock_non_corrige),
]
