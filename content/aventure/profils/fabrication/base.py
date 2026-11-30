# Base saine du profil « fabrication », exécutée une fois dans `odoo shell` (Odoo 19). Données fictives.
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Menuiserie Marcory SARL",
        "street": "Zone industrielle de Vridi",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 21 00 00 00",
    }
)
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Product = env["product.product"]  # noqa: F821


def _product(name, code, cost, price=0):
    return {"name": name, "default_code": code, "type": "consu", "is_storable": True,
            "standard_price": cost, "list_price": price}


plateau, pied, vis, assise = Product.create(
    [
        _product("Plateau de bureau en bois", "PLT-BOIS", 12000),
        _product("Pied métallique", "PIED-MET", 3500),
        _product("Vis à bois", "VIS-BOIS", 0),
        _product("Assise de chaise", "ASS-CH", 6000),
    ]
)
bureau, chaise = Product.create(
    [
        _product("Bureau standard", "BUR-STD", 0, 85000),
        _product("Chaise d'atelier", "CHA-ATL", 0, 32000),
    ]
)
stock = env["stock.warehouse"].search([], limit=1).lot_stock_id  # noqa: F821
for product, qty in ((plateau, 100), (pied, 400), (vis, 1000), (assise, 60)):
    env["stock.quant"]._update_available_quantity(product, stock, qty)  # noqa: F821

env["mrp.bom"].create(  # noqa: F821
    {
        "product_tmpl_id": bureau.product_tmpl_id.id,
        "product_qty": 1,
        "type": "normal",
        "bom_line_ids": [
            (0, 0, {"product_id": plateau.id, "product_qty": 1}),
            (0, 0, {"product_id": pied.id, "product_qty": 4}),
            (0, 0, {"product_id": vis.id, "product_qty": 16}),
        ],
    }
)
env.cr.commit()  # noqa: F821
