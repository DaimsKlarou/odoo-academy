"""Solution fabrication-deb-1."""


def _mo(odoo, origin):
    return odoo.search_read("mrp.production", [("origin", "=", origin)], ["id", "product_qty"])[0]


def _prod(odoo, code):
    return odoo.search_read("product.product", [("default_code", "=", code)], ["id"])[0]["id"]


def consume_all(odoo, mo):
    """Consomme les composants prévus (ce que fait l'interface automatiquement) avant de clôturer l'ordre."""
    for move in odoo.search_read("stock.move", [("raw_material_production_id", "=", mo)], ["id", "product_uom_qty"]):
        odoo.call("stock.move", "write", ids=[move["id"]], vals={"quantity": move["product_uom_qty"], "picked": True})


def solve(odoo):
    chaise = odoo.search_read("product.product", [("default_code", "=", "CHA-ATL")], ["product_tmpl_id"])[0]
    odoo.call("mrp.bom", "create", vals_list=[{
        "product_tmpl_id": chaise["product_tmpl_id"][0], "product_qty": 1,
        "bom_line_ids": [
            (0, 0, {"product_id": _prod(odoo, "ASS-CH"), "product_qty": 1}),
            (0, 0, {"product_id": _prod(odoo, "PIED-MET"), "product_qty": 4}),
            (0, 0, {"product_id": _prod(odoo, "VIS-BOIS"), "product_qty": 8}),
        ]}])

    ten = _mo(odoo, "Commande 10 bureaux")["id"]
    consume_all(odoo, ten)
    odoo.call("mrp.production", "write", ids=[ten], vals={"qty_producing": 10})
    odoo.call("mrp.production", "button_mark_done", ids=[ten])

    cours = _mo(odoo, "Commande en cours")["id"]
    scrap = odoo.call("stock.scrap", "create", vals_list=[{
        "product_id": _prod(odoo, "PLT-BOIS"), "scrap_qty": 2, "production_id": cours}])[0]
    odoo.call("stock.scrap", "action_validate", ids=[scrap])

    odoo.call("mrp.production", "action_cancel", ids=[_mo(odoo, "Lancé par erreur")["id"]])

    lot = _mo(odoo, "Lot fabriqué")["id"]
    ub = odoo.call("mrp.unbuild", "create", vals_list=[{
        "mo_id": lot, "product_id": _prod(odoo, "BUR-STD"), "product_qty": 2}])[0]
    odoo.call("mrp.unbuild", "action_unbuild", ids=[ub])

    vis = odoo.search_read("product.product", [("default_code", "=", "VIS-BOIS")], ["id"])[0]["id"]
    odoo.call("product.product", "write", ids=[vis], vals={"standard_price": 25})
