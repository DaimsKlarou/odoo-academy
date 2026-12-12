# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Le technicien n'a pas de mot de passe : le correcteur passe par une clé API.
ci = env.ref("base.ci")  # noqa: F821
xof = env.ref("base.XOF")  # noqa: F821
xof.active = True

env.company.write(  # noqa: F821
    {
        "name": "Plateau Services Techniques",
        "street": "Avenue Chardy",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 20 21 22 23",
        "currency_id": xof.id,
    }
)

env["res.users"].with_context(no_reset_password=True).create(  # noqa: F821
    {
        "name": "Technicien Diabaté",
        "login": "t.diabate",
        "email": "t.diabate@plateau-services.example",
        "group_ids": [(6, 0, [env.ref("base.group_user").id])],  # noqa: F821
    }
)
env["res.partner"].create(  # noqa: F821
    [
        {"name": "Hôtel Ivoire Palace", "is_company": True, "city": "Abidjan", "country_id": ci.id},
        {"name": "Clinique des Palmiers", "is_company": True, "city": "Abidjan", "country_id": ci.id},
    ]
)
env.cr.commit()  # noqa: F821
