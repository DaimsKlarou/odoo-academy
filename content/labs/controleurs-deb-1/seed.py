# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Le secret du webhook est une valeur de démonstration propre à ce lab.
ci = env.ref("base.ci")  # noqa: F821
xof = env.ref("base.XOF")  # noqa: F821
xof.active = True

env.company.write(  # noqa: F821
    {
        "name": "Boutique Cacao d'Or",
        "street": "Boulevard de France, Riviera Palmeraie",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 22 40 00 00",
        "currency_id": xof.id,
    }
)
env["ir.config_parameter"].sudo().set_param("academy.webhook_secret", "demo-secret-boutique-cacao-dor")  # noqa: F821
env.cr.commit()  # noqa: F821
