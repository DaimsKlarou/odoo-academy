# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Les comptes n'ont pas de mot de passe : le correcteur passe par des clés API.
ci = env.ref("base.ci")  # noqa: F821
xof = env.ref("base.XOF")  # noqa: F821
xof.active = True

env.company.write(  # noqa: F821
    {
        "name": "Quincaillerie Adjamé SARL",
        "street": "Rue du Commerce",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 20 00 00 00",
        "currency_id": xof.id,
    }
)

Users = env["res.users"].with_context(no_reset_password=True)  # noqa: F821


def _user(name, login, groups):
    return Users.create(
        {
            "name": name,
            "login": login,
            "email": f"{login}@quincaillerie-adjame.example",
            "group_ids": [(6, 0, [env.ref(g).id for g in groups])],  # noqa: F821
        }
    )


user = "base.group_user"
own_documents = "sales_team.group_sale_salesman"  # Ventes / Utilisateur : ses propres documents
all_documents = "sales_team.group_sale_salesman_all_leads"  # Ventes / Utilisateur : tous les documents

seydou = _user("Seydou Coulibaly", "s.coulibaly", [user, own_documents])  # a quitté l'entreprise
mariam = _user("Mariam Kouamé", "m.kouame", [user, own_documents])
adama = _user("Adama Bamba", "a.bamba", [user, all_documents])  # voit les devis de tout le monde
kader = _user("Kader Diallo", "k.diallo", [user, "purchase.group_purchase_user", "base.group_system"])  # trop de droits

clients = env["res.partner"].create(  # noqa: F821
    [
        {"name": "BTP Cocody SARL", "is_company": True, "city": "Abidjan", "country_id": ci.id},
        {"name": "Quincaillerie du Plateau", "is_company": True, "city": "Abidjan", "country_id": ci.id},
        {"name": "Mairie de Yopougon", "is_company": True, "city": "Abidjan", "country_id": ci.id},
    ]
)
orders = env["sale.order"]  # noqa: F821
for vendeur, client in (
    (seydou, clients[0]),
    (seydou, clients[1]),
    (mariam, clients[1]),
    (mariam, clients[2]),
    (adama, clients[0]),
):
    orders.create({"partner_id": client.id, "user_id": vendeur.id})

# Les comptes clients sont ouverts à tous (valeur par défaut d'Odoo 19) : « Inscription libre ».
env["ir.config_parameter"].sudo().set_param("auth_signup.invitation_scope", "b2c")  # noqa: F821
env.cr.commit()  # noqa: F821
