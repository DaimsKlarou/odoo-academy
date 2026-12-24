"""Bonne correction de usine-int-2 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _id(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def solve(odoo):
    ligne = _id(
        odoo,
        "mrp.bom.line",
        [
            ("product_id.name", "=", "Parfum citronnelle"),
            ("bom_id.product_tmpl_id.name", "=", "Savon de ménage 24 x 400 g"),
        ],
    )
    odoo.call("mrp.bom.line", "write", ids=[ligne], vals={"product_qty": 2})

    cuisson = _id(
        odoo,
        "mrp.workorder",
        [("production_id.name", "=", "OF-2026-118"), ("workcenter_id.name", "=", "Cuisson")],
    )
    odoo.call("mrp.workorder", "write", ids=[cuisson], vals={"duration": 120})

    savon = _id(odoo, "product.product", [("name", "=", "Savon de ménage 24 x 400 g")])
    odoo.call("product.product", "button_bom_cost", ids=[savon])

    quant = _id(
        odoo,
        "stock.quant",
        [("product_id.name", "=", "Parfum citronnelle"), ("location_id.usage", "=", "internal")],
    )
    odoo.call("stock.quant", "write", ids=[quant], vals={"inventory_quantity": 38}, context={"inventory_mode": True})
    odoo.call("stock.quant", "action_apply_inventory", ids=[quant])

    ordre = _id(odoo, "mrp.production", [("name", "=", "OF-2026-118")])
    odoo.call(
        "mrp.production",
        "message_post",
        ids=[ordre],
        body=(
            "Parfum : 20 kg saisis dans la nomenclature au lieu de 2, soit 18 x 12 000 = 216 000 FCFA en trop. "
            "Cuisson : chronomètre oublié, 26 h au lieu de 2 h, soit 24 x 15 000 = 360 000 FCFA en trop. "
            "Les hausses de l'huile et du tarif de découpe sont justifiées : 33 000 FCFA."
        ),
        message_type="comment",
    )
