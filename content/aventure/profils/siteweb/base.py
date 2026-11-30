# Base saine du profil « siteweb », exécutée une fois dans `odoo shell` (Odoo 19). Toutes les données sont fictives.
# Les scénarios propres à chaque lab sont injectés ensuite par l'API (seed.py du lab).
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Atelier Kenté Cocody",
        "street": "Rue des Jardins",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": False,
        "email": False,
    }
)
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Partner = env["res.partner"]  # noqa: F821
Partner.create(
    [
        {"name": "Awa Gnahoré", "email": "awa.gnahore@example.test", "city": "Abidjan", "country_id": ci.id},
        {"name": "Boutique Marcory Déco", "is_company": True, "city": "Abidjan", "country_id": ci.id},
    ]
)
Product = env["product.template"]  # noqa: F821
Product.create(
    [
        {"name": "Pagne tissé Kenté (6 yards)", "default_code": "PAG-KEN", "type": "consu", "list_price": 45000,
         "sale_ok": True, "is_published": False, "invoice_policy": "order"},
        {"name": "Sac en raphia tressé", "default_code": "SAC-RAP", "type": "consu", "list_price": 18000,
         "sale_ok": True, "is_published": False, "invoice_policy": "order"},
        {"name": "Coussin brodé main", "default_code": "COU-BRO", "type": "consu", "list_price": 12000,
         "sale_ok": True, "is_published": False, "invoice_policy": "order"},
    ]
)
website = env["website"].search([], limit=1)  # noqa: F821
website.write({"name": "My Website"})
env.cr.commit()  # noqa: F821
