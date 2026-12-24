# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Données fictives. Les garanties et les dossiers viennent du module calcul_indemnite (data/exemples.xml).
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Rônier Assurances", "street": "Rue du Commerce", "city": "Abidjan", "country_id": ci.id})
env["res.users"].with_context(no_reset_password=True).create(  # noqa: F821
    {
        "name": "Awa Traoré (sinistres)",
        "login": "awa.sinistres",
        "tz": "Africa/Abidjan",
        "group_ids": [(6, 0, [env.ref("base.group_user").id, env.ref("base.group_partner_manager").id])],  # noqa: F821
    }
)
env.cr.commit()  # noqa: F821
