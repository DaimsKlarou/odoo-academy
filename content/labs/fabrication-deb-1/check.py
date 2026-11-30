"""Correcteur fabrication-deb-1 (exécuté par l'API, hors du lab)."""

BUREAU = [("product_id.default_code", "=", "BUR-STD")]


def _mo(ctx, origin):
    rows = ctx.odoo.search_read(
        "mrp.production", BUREAU + [("origin", "=", origin)], ["id", "name", "state", "qty_produced"]
    )
    return rows[0] if rows else None


def nomenclature(ctx):
    boms = ctx.odoo.search_read(
        "mrp.bom", [("product_tmpl_id.default_code", "=", "CHA-ATL")], ["id", "product_qty"]
    )
    if not boms:
        return False, "Aucune nomenclature pour la Chaise d'atelier."
    for bom in boms:
        lines = ctx.odoo.search_read(
            "mrp.bom.line", [("bom_id", "=", bom["id"])], ["product_id", "product_qty"]
        )
        qty = {}
        for line in lines:
            code = ctx.odoo.search_read("product.product", [("id", "=", line["product_id"][0])], ["default_code"])[0]["default_code"]
            qty[code] = qty.get(code, 0) + line["product_qty"] / bom["product_qty"]
        if qty == {"ASS-CH": 1, "PIED-MET": 4, "VIS-BOIS": 8}:
            return True, "Nomenclature de la chaise correcte."
    return False, "La nomenclature doit contenir 1 assise de chaise, 4 pieds métalliques et 8 vis à bois (pour 1 chaise)."


def production_terminee(ctx):
    mo = _mo(ctx, "Commande 10 bureaux")
    if not mo:
        return False, "L'ordre de fabrication de 10 bureaux a disparu."
    if mo["state"] != "done":
        return False, "L'ordre de fabrication de 10 bureaux n'est pas terminé."
    if round(mo["qty_produced"]) != 10:
        return False, f"{mo['qty_produced']:g} bureaux produits au lieu de 10."
    return True, f"Ordre {mo['name']} terminé : 10 bureaux produits."


def rebut(ctx):
    mo = _mo(ctx, "Commande en cours")
    if not mo:
        return False, "L'ordre de fabrication en cours a disparu."
    scraps = ctx.odoo.search_read(
        "stock.scrap",
        [("production_id", "=", mo["id"]), ("product_id.default_code", "=", "PLT-BOIS"), ("state", "=", "done")],
        ["scrap_qty"],
    )
    qty = sum(s["scrap_qty"] for s in scraps)
    if qty != 2:
        return False, f"{qty:g} plateaux déclarés en rebut depuis l'ordre au lieu de 2 (bouton « Rebut » de l'ordre)."
    return True, "2 plateaux mis au rebut depuis l'ordre de fabrication."


def ordre_annule(ctx):
    mo = _mo(ctx, "Lancé par erreur")
    if not mo:
        return False, "L'ordre de 30 bureaux a été supprimé : il fallait l'annuler."
    if mo["state"] != "cancel":
        return False, "L'ordre de 30 bureaux n'est pas annulé."
    return True, "Ordre annulé et conservé."


def demontage(ctx):
    mo = _mo(ctx, "Lot fabriqué")
    if not mo:
        return False, "L'ordre du lot de 5 bureaux a disparu."
    unbuilds = ctx.odoo.search_read("mrp.unbuild", [("mo_id", "=", mo["id"]), ("state", "=", "done")], ["product_qty"])
    qty = sum(u["product_qty"] for u in unbuilds)
    if qty != 2:
        return False, f"{qty:g} bureaux démontés au lieu de 2 (bouton « Démonter » de l'ordre terminé)."
    return True, "2 bureaux démontés."


def cout_vis(ctx):
    vis = ctx.odoo.search_read("product.product", [("default_code", "=", "VIS-BOIS")], ["standard_price"])[0]
    if round(vis["standard_price"], 2) != 25:
        return False, f"Le coût de la vis à bois est de {vis['standard_price']:g} F au lieu de 25 F."
    return True, "Coût de la vis à bois : 25 F."


def garde_conservation(ctx):
    n = ctx.odoo.search_count("mrp.production", BUREAU)
    if n < 4:
        return False, "Un ordre de fabrication a été supprimé."
    return True, "Aucun ordre de fabrication supprimé."


CHECKS = [
    ("nomenclature", "Nomenclature de la Chaise d'atelier", nomenclature),
    ("production", "Ordre de 10 bureaux terminé", production_terminee),
    ("rebut", "2 plateaux mis au rebut depuis l'ordre en cours", rebut),
    ("annulation", "Ordre de 30 bureaux annulé, pas supprimé", ordre_annule),
    ("demontage", "2 bureaux du lot démontés", demontage),
    ("cout", "Coût de la vis à bois corrigé", cout_vis),
    ("garde-conservation", "Aucun ordre de fabrication supprimé", garde_conservation),
]
