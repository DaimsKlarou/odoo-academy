"""État initial achats-deb-1 : deux demandes de prix en brouillon."""


def _id(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def seed(odoo):
    cimenterie = _id(odoo, "res.partner", [("name", "=", "Cimenterie de Vridi")])
    ferronnerie = _id(odoo, "res.partner", [("name", "=", "Ferronnerie du Plateau")])
    ciment = _id(odoo, "product.product", [("default_code", "=", "CIM-50")])
    fer = _id(odoo, "product.product", [("default_code", "=", "FER-10")])
    odoo.call(
        "purchase.order",
        "create",
        vals_list=[
            {
                "partner_id": cimenterie,
                "order_line": [(0, 0, {"product_id": ciment, "product_qty": 200, "price_unit": 5000})],
            },
            {
                "partner_id": ferronnerie,
                "order_line": [(0, 0, {"product_id": fer, "product_qty": 100, "price_unit": 3300})],
            },
        ],
    )
