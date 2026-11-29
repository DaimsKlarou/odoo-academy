"""Bonne correction de v03-m01."""


def solve(odoo):
    wh = odoo.search_read("stock.warehouse", [], ["id", "lot_stock_id"], limit=1)[0]
    lot_stock = wh["lot_stock_id"][0]
    tole = odoo.search_read("product.product", [("default_code", "=", "TOL-3")], ["id", "product_tmpl_id"])[0]

    receipts = odoo.search_read("stock.picking.type", [("warehouse_id", "=", wh["id"]), ("code", "=", "incoming")], ["id"])[0]["id"]
    odoo.call("stock.picking.type", "write", ids=[receipts], vals={"default_location_dest_id": lot_stock})

    litiges = odoo.search_read("stock.location", [("name", "=", "Zone Litiges")], ["id"])[0]["id"]
    internal = odoo.search_read("stock.picking.type", [("warehouse_id", "=", wh["id"]), ("code", "=", "internal")], ["id"])[0]["id"]
    transfer = odoo.call(
        "stock.picking",
        "create",
        vals_list=[
            {
                "picking_type_id": internal,
                "location_id": litiges,
                "location_dest_id": lot_stock,
                "move_ids": [
                    (0, 0, {"product_id": tole["id"], "product_uom_qty": 80, "location_id": litiges, "location_dest_id": lot_stock})
                ],
            }
        ],
    )[0]
    odoo.call("stock.picking", "action_confirm", ids=[transfer])
    odoo.call("stock.picking", "button_validate", ids=[transfer])

    vendor = odoo.search_read("res.partner", [("name", "=", "Ferronnerie du Plateau")], ["id"])[0]["id"]
    odoo.call(
        "product.supplierinfo",
        "create",
        vals_list=[{"partner_id": vendor, "product_tmpl_id": tole["product_tmpl_id"][0], "price": 7000, "min_qty": 1}],
    )
    pending = odoo.search_read("stock.picking", [("origin", "=", "Mise en rayon tôles")], ["id"])
    if pending:
        odoo.call("stock.picking", "action_assign", ids=[pending[0]["id"]])
