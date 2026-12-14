# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
ci = env.ref("base.ci")  # noqa: F821
xof = env.ref("base.XOF")  # noqa: F821
xof.active = True

env.company.write(  # noqa: F821
    {
        "name": "Distri-Plus Yopougon",
        "street": "Zone industrielle de Yopougon, lot 42",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 23 45 00 00",
        "currency_id": xof.id,
    }
)
env.cr.commit()  # noqa: F821
