# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Les trois contrats viennent du module primes_recurrentes (data/contrats.xml).
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Assurances Tamarin", "street": "Boulevard du Gabon", "city": "Abidjan", "country_id": ci.id})
env["res.users"].with_context(no_reset_password=True).create(  # noqa: F821
    {
        "name": "Mireille Zadi (guichet)",
        "login": "mireille.caisse",
        "tz": "Africa/Abidjan",
        "group_ids": [(6, 0, [env.ref("base.group_user").id])],  # noqa: F821
    }
)
env.cr.commit()  # noqa: F821
