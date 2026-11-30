# Base saine du profil « crm », exécutée une fois dans `odoo shell` (Odoo 19). Toutes les données sont fictives.
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Distribution Marcory SARL",
        "street": "Rue du Canal",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 21 00 00 00",
    }
)
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

env["res.partner"].create(  # noqa: F821
    [
        {"name": "Hôtel Lagune Plateau", "is_company": True, "city": "Abidjan", "country_id": ci.id},
        {"name": "Cabinet Kouassi & Associés", "is_company": True, "city": "Abidjan", "country_id": ci.id},
        {"name": "Clinique Riviera", "is_company": True, "city": "Abidjan", "country_id": ci.id},
        {"name": "Restaurant Le Maquis de Yopougon", "is_company": True, "city": "Abidjan", "country_id": ci.id},
    ]
)
env["product.product"].create(  # noqa: F821
    [
        {"name": "Bureau de direction", "default_code": "BUR-DIR", "type": "consu", "list_price": 185000},
        {"name": "Fauteuil ergonomique", "default_code": "FAU-ERG", "type": "consu", "list_price": 95000},
        {"name": "Armoire de rangement", "default_code": "ARM-RNG", "type": "consu", "list_price": 120000},
    ]
)
env.cr.commit()  # noqa: F821
