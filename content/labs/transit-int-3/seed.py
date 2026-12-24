# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Données fictives. Les grilles et les conteneurs viennent du module frais_conteneur (data/exemples.xml).
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Transit de l'Escale SARL", "street": "Rue des Conteneurs", "city": "Abidjan"})
company.country_id = ci
env["res.users"].with_context(no_reset_password=True).create(  # noqa: F821
    {
        "name": "Yao Brou (dossiers)",
        "login": "yao.dossiers",
        "tz": "Africa/Abidjan",
        "group_ids": [(6, 0, [env.ref("base.group_user").id, env.ref("base.group_partner_manager").id])],  # noqa: F821
    }
)
env.cr.commit()  # noqa: F821
