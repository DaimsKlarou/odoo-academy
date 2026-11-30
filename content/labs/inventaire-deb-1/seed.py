"""État initial inventaire-deb-1 : une réception et une livraison prêtes, un ancien emplacement."""


def _id(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def seed(odoo):
    wh = odoo.search_read("stock.warehouse", [], ["lot_stock_id", "in_type_id", "out_type_id"], limit=1)[0]
    stock = wh["lot_stock_id"][0]
    cimenterie = _id(odoo, "res.partner", [("name", "=", "Cimenterie de Vridi")])
    btp = _id(odoo, "res.partner", [("name", "=", "BTP Cocody SARL")])
    ciment = _id(odoo, "product.product", [("default_code", "=", "CIM-50")])
    supplier_loc = _id(odoo, "stock.location", [("usage", "=", "supplier")])
    customer_loc = _id(odoo, "stock.location", [("usage", "=", "customer")])
    uom = odoo.search_read("product.product", [("id", "=", ciment)], ["uom_id"])[0]["uom_id"][0]

    odoo.call("stock.location", "create", vals_list=[
        {"name": "Zone Yopougon (ancienne)", "usage": "internal", "location_id": stock}])

    def picking(ptype, partner, src, dst, qty):
        pid = odoo.call("stock.picking", "create", vals_list=[{
            "picking_type_id": ptype, "partner_id": partner, "location_id": src, "location_dest_id": dst,
            "move_ids": [(0, 0, {"product_id": ciment, "product_uom_qty": qty,
                                 "product_uom": uom, "location_id": src, "location_dest_id": dst})],
        }])[0]
        odoo.call("stock.picking", "action_confirm", ids=[pid])
        odoo.call("stock.picking", "action_assign", ids=[pid])

    picking(wh["in_type_id"][0], cimenterie, supplier_loc, stock, 100)
    picking(wh["out_type_id"][0], btp, stock, customer_loc, 50)
