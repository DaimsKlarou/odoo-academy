# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
ci = env.ref("base.ci")  # noqa: F821
xof = env.ref("base.XOF")  # noqa: F821
xof.active = True

env.company.write(  # noqa: F821
    {
        "name": "Distribution Treichville SARL",
        "street": "Rue des Brasseurs",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 21 00 00 00",
        "currency_id": xof.id,
    }
)

Partner = env["res.partner"]  # noqa: F821
Partner.create(
    [
        {
            "name": "Lagune Matériaux SARL",
            "is_company": True,
            "street": "Zone industrielle de Yopougon",
            "city": "Abidjan",
            "country_id": ci.id,
            "phone": "+225 27 23 45 67 89",
        },
        {
            "name": "LAGUNE MATERIAUX SARL",
            "is_company": True,
            "country_id": ci.id,
            "email": "contact@lagune-materiaux.example",
        },
        {
            "name": "Koné & Fils",
            "is_company": True,
            "street": "Boulevard Nangui Abrogoua",
            "city": "Abidjan",
            "country_id": ci.id,
        },
        {
            "name": "Ibrahim Koné",
            "email": "ibrahim.kone@kone-fils.example",
            "phone": "+225 07 00 11 22 33",
            "country_id": ci.id,
        },
        {
            "name": "Ancien Fournisseur Plateau",
            "is_company": True,
            "city": "Abidjan",
            "country_id": ci.id,
        },
    ]
)
env.cr.commit()  # noqa: F821
