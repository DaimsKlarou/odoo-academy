# Base saine du profil « tech » (identique à « gestion », avec les automatisations en plus), exécutée une fois dans `odoo shell` (Odoo 19). Données fictives.
# Les anomalies propres à chaque défi sont injectées ensuite par l'API (seed.py du défi).
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Matériaux Treichville SARL",
        "street": "Boulevard de Marseille",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 21 00 00 00",
    }
)
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Partner = env["res.partner"]  # noqa: F821
Partner.create(
    [
        {"name": "BTP Cocody SARL", "is_company": True, "city": "Abidjan", "country_id": ci.id},
        {"name": "Quincaillerie Adjamé", "is_company": True, "city": "Abidjan", "country_id": ci.id},
        {"name": "Ferronnerie du Plateau", "is_company": True, "city": "Abidjan", "country_id": ci.id},
        {"name": "Cimenterie de Vridi", "is_company": True, "city": "Abidjan", "country_id": ci.id},
    ]
)
Product = env["product.product"]  # noqa: F821
ciment, fer = Product.create(
    [
        {
            "name": "Ciment CPJ 45 (sac de 50 kg)", "default_code": "CIM-50", "type": "consu",
            "is_storable": True, "list_price": 6500, "standard_price": 5000, "invoice_policy": "order",
        },
        {
            "name": "Fer à béton 10 mm (barre de 12 m)", "default_code": "FER-10", "type": "consu",
            "is_storable": True, "list_price": 4200, "standard_price": 3300, "invoice_policy": "order",
        },
    ]
)  # fmt: skip
stock = env["stock.warehouse"].search([], limit=1).lot_stock_id  # noqa: F821
for product, qty in ((ciment, 500), (fer, 300)):
    env["stock.quant"]._update_available_quantity(product, stock, qty)  # noqa: F821
env.cr.commit()  # noqa: F821
