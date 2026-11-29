# Base saine du profil « paie », exécutée une fois dans `odoo shell` (Odoo 19). Toutes les données sont fictives.
# Les taux ci-dessous sont des taux INTERNES FICTIFS de l'entreprise de démonstration, pas des taux officiels.
# Les anomalies propres à chaque défi sont injectées ensuite par l'API (seed.py du défi).
from datetime import date, timedelta

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Commerce Bastion SARL",
        "street": "Avenue des Fleurs",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 21 00 00 00",
    }
)
today = date.today()
structure_type = env.ref("hr.structure_type_employee")  # noqa: F821
structure = env.ref("hr_payroll.structure_002")  # noqa: F821  (« Regular Pay »)

# Règle maison : prime d'ancienneté interne de 5 % du salaire de base, rangée dans la catégorie « Allocation ».
env["hr.salary.rule"].create(  # noqa: F821
    {
        "name": "Prime d'ancienneté (taux interne fictif)",
        "code": "PRIME_ANC",
        "sequence": 50,
        "category_id": env.ref("hr_payroll.ALW").id,  # noqa: F821
        "struct_id": structure.id,
        "condition_select": "none",
        "amount_select": "code",
        "amount_python_compute": "result = categories['BASIC'] * 0.05",
    }
)

Employee = env["hr.employee"]  # noqa: F821
people = [
    ("Théodore Bamba", "Vendeur", 280000, 900),
    ("Rosine Zadi", "Caissière", 240000, 60),
    ("Mamadou Konaté", "Responsable de rayon", 420000, 1500),
    ("Sylvie Aka", "Comptable", 520000, 1200),
    ("Cédric Ouattara", "Magasinier", 260000, 700),
    ("Prisca Dago", "Vendeuse", 250000, 500),
]
for name, job, wage, seniority_days in people:
    employee = Employee.create({"name": name, "job_title": job, "tz": "Africa/Abidjan"})
    employee.version_id.write(
        {
            "contract_date_start": today - timedelta(days=seniority_days),
            "wage": wage,
            "structure_type_id": structure_type.id,
        }
    )
env.cr.commit()  # noqa: F821
