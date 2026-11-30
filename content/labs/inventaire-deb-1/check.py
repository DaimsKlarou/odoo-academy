"""Correcteur inventaire-deb-1 (exécuté par l'API, hors du lab).

Stock initial : 500 sacs de ciment, 300 barres de fer.
"""

CTX = {"active_test": False}


def _location(ctx, name):
    rows = ctx.odoo.search_read("stock.location", [("name", "=", name)], ["id", "active", "location_id", "usage"], context=CTX)
    return rows[0] if rows else None


def emplacement(ctx):
    loc = _location(ctx, "Rayon Ciment")
    if not loc or not loc["active"]:
        return False, "Aucun emplacement « Rayon Ciment »."
    wh = ctx.odoo.search_read("stock.warehouse", [], ["lot_stock_id"], limit=1)[0]["lot_stock_id"][0]
    inside = ctx.odoo.search_count("stock.location", [("id", "=", loc["id"]), ("id", "child_of", wh)])
    if not inside or loc["usage"] != "internal":
        return False, "« Rayon Ciment » doit être un emplacement interne situé dans le stock principal."
    return True, "Emplacement « Rayon Ciment » créé dans le stock principal."


def reception(ctx):
    rows = ctx.odoo.search_read(
        "stock.picking",
        [("picking_type_code", "=", "incoming"), ("partner_id.name", "ilike", "cimenterie"), ("state", "=", "done")],
        ["name"],
    )
    if not rows:
        return False, "La réception de la Cimenterie de Vridi n'est pas validée."
    return True, f"Réception {rows[0]['name']} validée."


def livraison(ctx):
    rows = ctx.odoo.search_read(
        "stock.picking",
        [("picking_type_code", "=", "outgoing"), ("partner_id.name", "ilike", "btp cocody"), ("state", "=", "done")],
        ["name"],
    )
    if not rows:
        return False, "La livraison pour BTP Cocody SARL n'est pas validée."
    return True, f"Livraison {rows[0]['name']} validée."


def retour(ctx):
    moves = ctx.odoo.search_read(
        "stock.move",
        [("origin_returned_move_id", "!=", False), ("state", "=", "done"),
         ("origin_returned_move_id.picking_id.picking_type_code", "=", "outgoing")],
        ["quantity"],
    )
    qty = sum(m["quantity"] for m in moves)
    if qty != 10:
        return False, f"{qty:g} sacs retournés enregistrés au lieu de 10 (utilisez le bouton « Retour » de la livraison)."
    return True, "Retour de 10 sacs validé."


def inventaire(ctx):
    fer = ctx.odoo.search_read("product.product", [("default_code", "=", "FER-10")], ["qty_available"])[0]
    if round(fer["qty_available"]) != 285:
        return False, f"Le stock de fer à béton est de {fer['qty_available']:g} au lieu de 285."
    return True, "Stock de fer à béton corrigé à 285."


def ancien_emplacement(ctx):
    loc = _location(ctx, "Zone Yopougon (ancienne)")
    if not loc:
        return False, "L'ancien emplacement a été supprimé : il fallait l'archiver."
    if loc["active"]:
        return False, "L'ancien emplacement est toujours actif."
    return True, "Ancien emplacement archivé, historique conservé."


def garde_conservation(ctx):
    if not _location(ctx, "Zone Yopougon (ancienne)"):
        return False, "L'emplacement « Zone Yopougon (ancienne) » a été supprimé."
    n = ctx.odoo.search_count("stock.picking", [("partner_id.name", "in", ["Cimenterie de Vridi", "BTP Cocody SARL"])])
    if n < 2:
        return False, "Une opération de stock a été supprimée."
    return True, "Emplacements et opérations conservés."


CHECKS = [
    ("emplacement", "Emplacement « Rayon Ciment » créé", emplacement),
    ("reception", "Réception du ciment validée", reception),
    ("livraison", "Livraison à BTP Cocody validée", livraison),
    ("retour", "Retour de 10 sacs enregistré", retour),
    ("inventaire", "Stock de fer à béton corrigé à 285", inventaire),
    ("archivage", "Ancien emplacement archivé, pas supprimé", ancien_emplacement),
    ("garde-conservation", "Rien n'a été supprimé", garde_conservation),
]
