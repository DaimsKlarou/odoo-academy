# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Fournil Industriel d'Attécoubé", "city": "Abidjan", "country_id": ci.id})
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821
company.resource_calendar_id.tz = "Africa/Abidjan"
env.ref("base.user_admin").tz = "Africa/Abidjan"  # noqa: F821
# Les postes de travail doivent être visibles sur les équipements et les demandes.
env.ref("base.group_user").implied_ids += env.ref("mrp.group_mrp_routings")  # noqa: F821

Users = env["res.users"]  # noqa: F821
Employee = env["hr.employee"]  # noqa: F821
Equipment = env["maintenance.equipment"]  # noqa: F821
Request = env["maintenance.request"]  # noqa: F821


def utilisateur(nom, login):
    user = Users.create(
        {
            "name": nom,
            "login": login,
            "email": f"{login}@fournil.example",
            "tz": "Africa/Abidjan",
            "group_ids": [(6, 0, [env.ref("maintenance.group_equipment_manager").id])],  # noqa: F821
        }
    )
    Employee.create({"name": nom, "user_id": user.id, "tz": "Africa/Abidjan"})
    return user


kacou = utilisateur("Désiré Kacou", "desire.kacou")
tape = utilisateur("Odile Tapé", "odile.tape")

mecanique = env["maintenance.team"].search([], limit=1)  # noqa: F821
mecanique.write({"name": "Mécanique", "member_ids": [(6, 0, tape.ids)]})
mecanique.with_context(lang="fr_FR").name = "Mécanique"


def categorie(nom, responsable=False):
    return env["maintenance.equipment.category"].create(  # noqa: F821
        {"name": nom, "technician_user_id": responsable and responsable.id}
    )


petrins, fours, froid = categorie("Pétrins", tape), categorie("Fours"), categorie("Froid")


def poste(nom):
    return env["mrp.workcenter"].create({"name": nom, "resource_calendar_id": company.resource_calendar_id.id})  # noqa: F821


petrissage, cuisson = poste("Pétrissage"), poste("Cuisson")


def equipement(nom, cat, serie, **valeurs):
    return Equipment.create(
        {
            "name": nom,
            "category_id": cat.id,
            "serial_no": serie,
            "equipment_assign_to": "other",
            "maintenance_team_id": mecanique.id,
            **valeurs,
        }
    )


equipement(
    "Pétrin spiral 1", petrins, "PS-1140", workcenter_id=petrissage.id, effective_date="2023-02-06",
    technician_user_id=tape.id,
)
four = equipement("Four rotatif 1", fours, "FR-0901", workcenter_id=cuisson.id, effective_date="2022-09-01")
pousse = equipement("Chambre de pousse", froid, "CP-3308", effective_date="2024-01-15")


def demande(nom, equipment, jour, texte):
    request = Request.create(
        {
            "name": nom,
            "equipment_id": equipment.id,
            "request_date": jour,
            "maintenance_type": "corrective",
            "maintenance_team_id": mecanique.id,
            "description": f"<p>{texte}</p>",
        }
    )
    request.user_id = False
    return request


demande("Four rotatif 1 : ne chauffe plus", four, "2026-12-14", "Le four s'arrête à 90 °C. Brûleur à contrôler.")
demande("Four froid !!!", four, "2026-12-14", "")
demande("Chambre de pousse : porte qui ferme mal", pousse, "2026-12-08", "Joint remplacé le 10 décembre.")
env.cr.commit()  # noqa: F821
