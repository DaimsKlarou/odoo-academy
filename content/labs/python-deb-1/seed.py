# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Ce lab se joue dans l'espace de code : la base ne contient que la société.
ci = env.ref("base.ci")  # noqa: F821
xof = env.ref("base.XOF")  # noqa: F821
xof.active = True

env.company.write(  # noqa: F821
    {
        "name": "Lagune Logistique",
        "street": "Zone 4, rue du Canal",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 21 00 00 00",
        "currency_id": xof.id,
    }
)
env.cr.commit()  # noqa: F821
