# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives : un distributeur de produits frais avec un dépôt à Vridi.
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Lagune Frais Distribution SARL",
        "street": "Zone portuaire de Vridi",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 21 00 00 10",
    }
)
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

warehouse = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1)  # noqa: F821
warehouse.name = "Dépôt de Vridi"

frais = env["product.category"].create({"name": "Produits frais"})  # noqa: F821
articles = [
    ("Yaourt nature 1 L", "YAO-1", 1200, 800, 500),
    ("Lait caillé sucré 500 ml", "LCS-05", 700, 450, 300),
    ("Jus de bissap 1 L", "BIS-1", 1000, 600, 200),
]
for name, code, price, cost, qty in articles:
    product = env["product.product"].create(  # noqa: F821
        {
            "name": name,
            "default_code": code,
            "categ_id": frais.id,
            "type": "consu",
            "is_storable": True,
            "available_in_pos": True,
            "list_price": price,
            "standard_price": cost,
        }
    )
    env["stock.quant"]._update_available_quantity(product, warehouse.lot_stock_id, qty)  # noqa: F821

Partner = env["res.partner"]  # noqa: F821
for name, city in (("Superette Koumassi Centre", "Abidjan"), ("Boutique Abobo Gare", "Abidjan")):
    Partner.create({"name": name, "city": city, "country_id": ci.id, "is_company": True})

env.cr.commit()  # noqa: F821
