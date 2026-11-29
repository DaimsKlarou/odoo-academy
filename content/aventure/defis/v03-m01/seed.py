"""Scénario v03-m01 : réceptions routées vers une zone litige, stock reçu au mauvais endroit, règle de réassort sans fournisseur."""


def _one(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def seed(odoo):
    # Emplacements multiples et transferts internes.
    settings = odoo.call("res.config.settings", "create", vals_list=[{"group_stock_multi_locations": True}])[0]
    odoo.call("res.config.settings", "execute", ids=[settings])

    wh = odoo.search_read("stock.warehouse", [], ["id", "lot_stock_id"], limit=1)[0]
    lot_stock = wh["lot_stock_id"][0]
    wh_view = odoo.search_read("stock.location", [("id", "=", lot_stock)], ["location_id"])[0]["location_id"][0]
    litiges = odoo.call(
        "stock.location", "create", vals_list=[{"name": "Zone Litiges", "usage": "internal", "location_id": wh_view}]
    )[0]
    rayon = odoo.call(
        "stock.location", "create", vals_list=[{"name": "Rayon A", "usage": "internal", "location_id": lot_stock}]
    )[0]

    vendor = _one(odoo, "res.partner", [("name", "=", "Ferronnerie du Plateau")])
    buy = _one(odoo, "stock.route", [("name", "ilike", "Buy")])
    tole = odoo.call(
        "product.product",
        "create",
        vals_list=[
            {
                "name": "Tôle ondulée 3 m",
                "default_code": "TOL-3",
                "type": "consu",
                "is_storable": True,
                "list_price": 9000,
                "standard_price": 7000,
                "route_ids": [(6, 0, [buy])],
            }
        ],
    )[0]

    # Anomalie 1 : les réceptions arrivent par défaut dans la zone litiges.
    receipts = _one(odoo, "stock.picking.type", [("warehouse_id", "=", wh["id"]), ("code", "=", "incoming")])
    odoo.call("stock.picking.type", "write", ids=[receipts], vals={"default_location_dest_id": litiges})

    # Anomalie 2 : 80 tôles reçues et validées, donc dans la zone litiges.
    order = odoo.call(
        "purchase.order",
        "create",
        vals_list=[
            {
                "partner_id": vendor,
                "order_line": [(0, 0, {"product_id": tole, "product_qty": 80, "price_unit": 7000})],
            }
        ],
    )[0]
    odoo.call("purchase.order", "button_confirm", ids=[order])
    picking = odoo.search_read("stock.picking", [("purchase_id", "=", order)], ["id"])[0]["id"]
    odoo.call("stock.picking", "button_validate", ids=[picking])

    # La confirmation de l'achat a mémorisé le fournisseur sur l'article : on le retire.
    sellers = odoo.search_read("product.supplierinfo", [("product_id", "=", tole)], ["id"])
    sellers += odoo.search_read("product.supplierinfo", [("product_tmpl_id.product_variant_ids", "in", [tole])], ["id"])
    ids = sorted({s["id"] for s in sellers})
    if ids:
        odoo.call("product.supplierinfo", "unlink", ids=ids)

    # Mise en rayon de 30 tôles depuis le stock principal : bloquée faute de stock disponible.
    internal = _one(odoo, "stock.picking.type", [("warehouse_id", "=", wh["id"]), ("code", "=", "internal")])
    transfer = odoo.call(
        "stock.picking",
        "create",
        vals_list=[
            {
                "picking_type_id": internal,
                "location_id": lot_stock,
                "location_dest_id": rayon,
                "origin": "Mise en rayon tôles",
                "move_ids": [
                    (0, 0, {"product_id": tole, "product_uom_qty": 30, "location_id": lot_stock, "location_dest_id": rayon})
                ],
            }
        ],
    )[0]
    odoo.call("stock.picking", "action_confirm", ids=[transfer])

    # Anomalie 3 : règle de réassort active, mais article sans fournisseur.
    odoo.call(
        "stock.warehouse.orderpoint",
        "create",
        vals_list=[
            {
                "product_id": tole,
                "location_id": lot_stock,
                "warehouse_id": wh["id"],
                "route_id": buy,
                "product_min_qty": 100,
                "product_max_qty": 300,
            }
        ],
    )
