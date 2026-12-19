# Exécuté dans `odoo shell` après l'installation de la base (avec données de démonstration), avant les applications.
# La société de démonstration d'Odoo est américaine : les modules propres à un pays s'installent selon le pays des
# sociétés, et l'image des labs ne contient que les localisations enseignées. On la place donc en Côte d'Ivoire.
ci = env.ref("base.ci")  # noqa: F821
xof = env.ref("base.XOF")  # noqa: F821
xof.active = True
env.company.write({"country_id": ci.id, "currency_id": xof.id, "city": "Abidjan", "state_id": False, "zip": False})  # noqa: F821
env.cr.commit()  # noqa: F821
