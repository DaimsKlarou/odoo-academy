# Base saine du profil « rh », exécutée une fois dans `odoo shell` (Odoo 19). Toutes les données sont fictives.
# Les anomalies propres à chaque défi sont injectées ensuite par l'API (seed.py du défi).
from datetime import date, timedelta

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Logistique Lagune SARL",
        "street": "Rue des Brasseurs",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 21 00 00 00",
    }
)
today = date.today()

# Calendriers de travail : 40 h (lundi-vendredi, 8 h par jour) et 45 h (9 h par jour) pour le personnel d'entrepôt posté.
Calendar = env["resource.calendar"]  # noqa: F821


def _calendar(name, end_afternoon):
    attendances = []
    for day in "01234":
        attendances.append((0, 0, {"name": f"Matin {day}", "dayofweek": day, "hour_from": 8, "hour_to": 12, "day_period": "morning"}))
        attendances.append(
            (0, 0, {"name": f"Après-midi {day}", "dayofweek": day, "hour_from": 13, "hour_to": end_afternoon, "day_period": "afternoon"})
        )
    return Calendar.create({"name": name, "tz": "Africa/Abidjan", "attendance_ids": [(5, 0, 0)] + attendances})


cal40 = _calendar("Bureau 40 h", 17)
cal45 = _calendar("Entrepôt 45 h", 18)

# Départements et employés fictifs.
Department = env["hr.department"]  # noqa: F821
logistique, admin = Department.create([{"name": "Logistique"}, {"name": "Administration"}])
Employee = env["hr.employee"]  # noqa: F821
rh_manager = Employee.create({"name": "Nadège Tano", "job_title": "Responsable RH", "department_id": admin.id,
                              "resource_calendar_id": cal40.id, "contract_date_start": today - timedelta(days=900)})
Employee.create(
    [
        {"name": "Awa Sidibé", "job_title": "Magasinière", "department_id": logistique.id, "parent_id": rh_manager.id,
         "resource_calendar_id": cal40.id, "contract_date_start": today - timedelta(days=400), "tz": "Africa/Abidjan"},
        {"name": "Yves Gnagne", "job_title": "Chef d'équipe entrepôt", "department_id": logistique.id,
         "parent_id": rh_manager.id, "resource_calendar_id": cal45.id, "contract_date_start": today - timedelta(days=700),
         "tz": "Africa/Abidjan"},
        {"name": "Konan Assi", "job_title": "Préparateur de commandes", "department_id": logistique.id,
         "parent_id": rh_manager.id, "resource_calendar_id": cal45.id, "contract_date_start": today - timedelta(days=182),
         "tz": "Africa/Abidjan"},
        {"name": "Estelle Kobenan", "job_title": "Assistante administrative", "department_id": admin.id,
         "parent_id": rh_manager.id, "resource_calendar_id": cal40.id, "contract_date_start": today - timedelta(days=250),
         "tz": "Africa/Abidjan"},
    ]
)

# Un valideur RH (Responsable des congés) et les types de congés de la société.
valideur = env["res.users"].create(  # noqa: F821
    {
        "name": "Nadège Tano (RH)",
        "login": "rh.valideur",
        "email": "rh.valideur@example.test",
        "company_ids": [(6, 0, [company.id])],
        "company_id": company.id,
    }
)
env.ref("base.group_user").write({"user_ids": [(4, valideur.id)]})  # noqa: F821
env.ref("hr_holidays.group_hr_holidays_user").write({"user_ids": [(4, valideur.id)]})  # noqa: F821
LeaveType = env["hr.leave.type"]  # noqa: F821
LeaveType.search([]).write({"active": False})
conge, maladie = LeaveType.create(
    [
        {"name": "Congé payé (2 jours par mois travaillé)", "requires_allocation": True, "leave_validation_type": "hr",
         "employee_requests": False, "responsible_ids": [(6, 0, [valideur.id])], "request_unit": "day"},
        {"name": "Absence maladie", "requires_allocation": False, "leave_validation_type": "hr",
         "responsible_ids": [(6, 0, [valideur.id])], "request_unit": "day"},
    ]
)
# Allocations saines : 2 jours par mois travaillé (plafonné à 24 jours par an).
Allocation = env["hr.leave.allocation"]  # noqa: F821
for emp in Employee.search([("name", "in", ["Awa Sidibé", "Yves Gnagne", "Estelle Kobenan", "Nadège Tano"])]):
    alloc = Allocation.create(
        {"name": "Droit annuel", "employee_id": emp.id, "holiday_status_id": conge.id, "number_of_days": 24,
         "date_from": today.replace(month=1, day=1)}
    )
    alloc.action_approve()
env.cr.commit()  # noqa: F821
