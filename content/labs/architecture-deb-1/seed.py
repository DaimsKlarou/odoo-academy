# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Les actions planifiées ne font rien de nuisible (elles comptent des contacts) : seule leur configuration compte.
ci = env.ref("base.ci")  # noqa: F821
xof = env.ref("base.XOF")  # noqa: F821
xof.active = True

env.company.write(  # noqa: F821
    {
        "name": "Transports Kouadio & Fils",
        "street": "Avenue 13, Yopougon",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 23 45 67 89",
        "currency_id": xof.id,
    }
)

partner_model = env.ref("base.model_res_partner")  # noqa: F821
Cron = env["ir.cron"]  # noqa: F821
Cron.create(
    [
        {
            "name": "Relance des devis expirés",
            "model_id": partner_model.id,
            "state": "code",
            "code": "model.search_count([])",
            "interval_number": 1,
            "interval_type": "days",
            "active": False,
        },
        {
            "name": "Recalcul des statistiques de flotte",
            "model_id": partner_model.id,
            "state": "code",
            "code": "model.search_count([])",
            "interval_number": 1,
            "interval_type": "minutes",
            "active": True,
        },
        {
            "name": "Facturation des abonnements",
            "model_id": partner_model.id,
            "state": "code",
            "code": "model.search_count([])",
            "interval_number": 1,
            "interval_type": "days",
            "active": True,
        },
    ]
)

# Ancienne adresse du serveur, restée depuis la migration. Sans « web.base.url.freeze », Odoo la remplace par
# l'adresse utilisée à chaque connexion d'un administrateur.
env["ir.config_parameter"].sudo().set_param("web.base.url", "http://localhost:8069")  # noqa: F821
env["ir.config_parameter"].sudo().search([("key", "=", "web.base.url.freeze")]).unlink()  # noqa: F821
env.cr.commit()  # noqa: F821
