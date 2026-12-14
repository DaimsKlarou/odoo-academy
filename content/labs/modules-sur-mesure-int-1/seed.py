# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Les deux commerciaux n'ont pas de mot de passe : seul le correcteur
# les utilise, avec une clé d'API créée au démarrage du lab.
ci = env.ref("base.ci")  # noqa: F821
xof = env.ref("base.XOF")  # noqa: F821
xof.active = True

env.company.write(  # noqa: F821
    {
        "name": "Agboville Assurances",
        "street": "Avenue Noguès, immeuble Alpha 2000",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 20 00 00 00",
        "currency_id": xof.id,
    }
)

Users = env["res.users"].with_context(no_reset_password=True)  # noqa: F821
internal = env.ref("base.group_user")  # noqa: F821
for name, login in [("Awa Diarra", "awa.diarra"), ("Koffi N'Guessan", "koffi.nguessan")]:
    Users.create(
        {
            "name": name,
            "login": login,
            "email": f"{login}@agboville-assurances.example",
            "group_ids": [(6, 0, [internal.id])],
        }
    )

for name in ("Cabinet Bamba & Associés", "Transports Yao Frères", "Pharmacie du Plateau", "Hôtel Les Cocotiers"):
    env["res.partner"].create(  # noqa: F821
        {"name": name, "is_company": True, "city": "Abidjan", "country_id": ci.id}
    )
env.cr.commit()  # noqa: F821
