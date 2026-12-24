# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Semaine traitée : du lundi 7 au dimanche 13 juin 2027.
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Vigie Ébrié Sécurité SARL", "city": "Abidjan", "country_id": ci.id})
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821
company.resource_calendar_id.tz = "Africa/Abidjan"
env.ref("base.user_admin").tz = "Africa/Abidjan"  # noqa: F821

rondier = env["planning.role"].create({"name": "Rondier"})  # noqa: F821
portier = env["planning.role"].create({"name": "Portier"})  # noqa: F821


def agent(nom, email, role=None):
    return env["hr.employee"].create(  # noqa: F821
        {
            "name": nom,
            "work_email": f"{email}@vigie-ebrie.example",
            "tz": "Africa/Abidjan",
            "date_version": "2026-01-01",
            "contract_date_start": "2026-01-01",
            "planning_role_ids": [(6, 0, role.ids if role else [])],
            "default_planning_role_id": role.id if role else False,
        }
    )


adama = agent("Adama Bamba", "adama.bamba", rondier)
brice = agent("Brice Yao", "brice.yao", rondier)
fabrice = agent("Fabrice Zadi", "fabrice.zadi", rondier)
clarisse = agent("Clarisse N'Dri", "clarisse.ndri", portier)
drissa = agent("Drissa Ouattara", "drissa.ouattara", portier)
hortense = agent("Hortense Aka", "hortense.aka", portier)
agent("Estelle Gnagne", "estelle.gnagne")

type_conge = env["hr.leave.type"].create(  # noqa: F821
    {"name": "Congés annuels", "requires_allocation": False, "leave_validation_type": "hr"}
)


def conge(employe, debut, fin):
    leave = env["hr.leave"].create(  # noqa: F821
        {
            "employee_id": employe.id,
            "holiday_status_id": type_conge.id,
            "request_date_from": debut,
            "request_date_to": fin,
        }
    )
    if leave.state != "validate":
        leave.action_approve()
    assert leave.state == "validate"


conge(brice, "2027-06-07", "2027-06-07")
conge(drissa, "2027-06-08", "2027-06-08")
conge(fabrice, "2027-06-10", "2027-06-11")


def poste(role, debut, fin, note, employe=None):
    env["planning.slot"].create(  # noqa: F821
        {
            "role_id": role.id,
            "resource_id": employe.resource_id.id if employe else False,
            "start_datetime": debut,
            "end_datetime": fin,
            "name": note,
        }
    )


for jour in range(7, 12):
    poste(rondier, f"2027-06-{jour:02d} 19:00:00", f"2027-06-{jour + 1:02d} 07:00:00", "Ronde de nuit, entrepôt Vridi")
for jour, employe in ((7, drissa), (9, hortense), (10, drissa), (11, clarisse)):
    poste(portier, f"2027-06-{jour:02d} 07:00:00", f"2027-06-{jour:02d} 19:00:00", "Accueil, siège Plateau", employe)
# La double affectation : deux sites, même jour, mêmes heures.
poste(portier, "2027-06-08 07:00:00", "2027-06-08 19:00:00", "Accueil, siège Plateau", clarisse)
poste(portier, "2027-06-08 07:00:00", "2027-06-08 19:00:00", "Accueil, résidence Riviera", clarisse)
# La semaine suivante est encore un brouillon de travail.
for jour in (14, 16):
    poste(portier, f"2027-06-{jour} 07:00:00", f"2027-06-{jour} 19:00:00", "Accueil, siège Plateau", hortense)
env.cr.commit()  # noqa: F821
