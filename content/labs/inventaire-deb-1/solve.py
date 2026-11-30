"""Solution inventaire-deb-1."""


def solve(odoo):
    wh = odoo.search_read("stock.warehouse", [], ["lot_stock_id"], limit=1)[0]
    stock = wh["lot_stock_id"][0]
    odoo.call("stock.location", "create", vals_list=[{"name": "Rayon Ciment", "usage": "internal", "location_id": stock}])

    for code in ("incoming", "outgoing"):
        pid = odoo.search_read("stock.picking", [("picking_type_code", "=", code), ("state", "=", "assigned")], ["id"])[0]["id"]
        odoo.call("stock.picking", "button_validate", ids=[pid])
        if code == "outgoing":
            ctx = {"active_id": pid, "active_model": "stock.picking", "active_ids": [pid]}
            wiz = odoo.call("stock.return.picking", "create", vals_list=[{}], context=ctx)[0]
            for line in odoo.search_read("stock.return.picking.line", [("wizard_id", "=", wiz)], ["id"]):
                odoo.call("stock.return.picking.line", "write", ids=[line["id"]], vals={"quantity": 10})
            odoo.call("stock.return.picking", "action_create_returns", ids=[wiz], context=ctx)
            ret = odoo.search_read("stock.picking", [("return_id", "=", pid)], ["id"], order="id desc", limit=1)[0]["id"]
            odoo.call("stock.picking", "button_validate", ids=[ret])

    # Inventaire physique du fer à béton.
    fer = odoo.search_read("product.product", [("default_code", "=", "FER-10")], ["id"])[0]["id"]
    ictx = {"inventory_mode": True}
    quant = odoo.search_read("stock.quant", [("product_id", "=", fer), ("location_id", "=", stock)], ["id"])[0]["id"]
    odoo.call("stock.quant", "write", ids=[quant], vals={"inventory_quantity": 285}, context=ictx)
    odoo.call("stock.quant", "action_apply_inventory", ids=[quant], context=ictx)

    old = odoo.search_read("stock.location", [("name", "=", "Zone Yopougon (ancienne)")], ["id"])[0]["id"]
    odoo.call("stock.location", "write", ids=[old], vals={"active": False})
