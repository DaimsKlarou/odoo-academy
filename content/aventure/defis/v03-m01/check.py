"""Correcteur v03-m01. 80 tôles reçues ; règle de réassort min 100 / max 300 ; mise en rayon de 30 tôles."""


def _wh(ctx):
    return ctx.odoo.search_read("stock.warehouse", [], ["id", "lot_stock_id"], limit=1)[0]


def _tole(ctx):
    return ctx.odoo.search_read("product.product", [("default_code", "=", "TOL-3")], ["id", "product_tmpl_id"])[0]


def type_reception(ctx):
    wh = _wh(ctx)
    lot_stock = wh["lot_stock_id"][0]
    ptype = ctx.odoo.search_read(
        "stock.picking.type", [("warehouse_id", "=", wh["id"]), ("code", "=", "incoming")], ["default_location_dest_id"]
    )[0]
    dest = ptype["default_location_dest_id"]
    if not dest:
        return False, "Le type d'opération de réception n'a aucun emplacement de destination."
    inside = ctx.odoo.search_read(
        "stock.location", [("id", "=", dest[0]), ("id", "child_of", lot_stock)], ["id"]
    )
    if not inside:
        return False, f"Les réceptions arrivent par défaut dans « {dest[1]} », hors du stock principal."
    return True, "Les réceptions arrivent dans le stock principal."


def stock_place(ctx):
    lot_stock = _wh(ctx)["lot_stock_id"][0]
    tole = _tole(ctx)["id"]
    quants = ctx.odoo.search_read(
        "stock.quant",
        [("product_id", "=", tole), ("location_id.usage", "=", "internal")],
        ["quantity", "location_id"],
    )
    in_main = {q["location_id"][0] for q in quants}
    main_ids = {
        r["id"] for r in ctx.odoo.search_read("stock.location", [("id", "child_of", lot_stock)], ["id"])
    }
    main = sum(q["quantity"] for q in quants if q["location_id"][0] in main_ids)
    outside = sum(q["quantity"] for q in quants if q["location_id"][0] not in main_ids)
    if outside > 0 or round(main) < 80:
        return False, f"{round(main)} tôles dans le stock principal, {round(outside)} ailleurs : le stock reçu n'est pas vendable."
    return True, "Les tôles reçues sont dans le stock principal."


def regle_fournisseur(ctx):
    tole = _tole(ctx)
    sellers = ctx.odoo.search_read("product.supplierinfo", [("product_tmpl_id", "=", tole["product_tmpl_id"][0])], ["id"])
    if not sellers:
        return False, "L'article n'a aucun fournisseur : la règle de réapprovisionnement ne peut rien commander."
    rules = ctx.odoo.search_read(
        "stock.warehouse.orderpoint", [("product_id", "=", tole["id"]), ("active", "=", True)], ["product_min_qty", "product_max_qty"]
    )
    if not rules or rules[0]["product_min_qty"] <= 0 or rules[0]["product_max_qty"] < rules[0]["product_min_qty"]:
        return False, "La règle de réapprovisionnement est absente ou incohérente."
    return True, "La règle de réapprovisionnement peut commander auprès d'un fournisseur."


def garde_regle(ctx):
    rules = ctx.odoo.search_read(
        "stock.warehouse.orderpoint", [("product_id.default_code", "=", "TOL-3"), ("active", "=", True)], ["id"]
    )
    if not rules:
        return False, "La règle de réapprovisionnement a été supprimée ou archivée."
    return True, "Règle de réapprovisionnement conservée."


def garde_reception(ctx):
    pickings = ctx.odoo.search_read(
        "stock.picking", [("purchase_id.partner_id.name", "=", "Ferronnerie du Plateau"), ("state", "=", "done")], ["id"]
    )
    if not pickings:
        return False, "La réception validée a été annulée ou supprimée."
    return True, "Réception conservée."


def garde_mise_en_rayon(ctx):
    transfers = ctx.odoo.search_read(
        "stock.picking", [("origin", "=", "Mise en rayon tôles"), ("state", "!=", "cancel")], ["id"]
    )
    if not transfers:
        return False, "Le transfert de mise en rayon a été supprimé ou annulé."
    return True, "Transfert de mise en rayon conservé."


CHECKS = [
    ("pb-type", "Réceptions", type_reception),
    ("pb-stock", "Stock reçu", stock_place),
    ("pb-regle", "Réassort", regle_fournisseur),
    ("garde-regle", "Règle de réapprovisionnement conservée", garde_regle),
    ("garde-reception", "Réception conservée", garde_reception),
    ("garde-rayon", "Transfert de mise en rayon conservé", garde_mise_en_rayon),
]
