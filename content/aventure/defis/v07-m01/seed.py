"""Scénario v07-m01 : employée sans structure, prime rangée dans une catégorie hors net, prêt illimité."""
from datetime import date, timedelta


def _one(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def _month(today):
    start = today.replace(day=1)
    end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return start, end


def seed(odoo):
    # 1) Rosine Zadi n'a plus de type de structure sur sa fiche : elle sera ignorée par le lot.
    rosine = _one(odoo, "hr.employee", [("name", "=", "Rosine Zadi")])
    version = _one(odoo, "hr.version", [("employee_id", "=", rosine)])
    odoo.call("hr.version", "write", ids=[version], vals={"structure_type_id": False})

    # 2) La prime d'ancienneté est rangée dans la catégorie « Contribution de l'entreprise ».
    rule = _one(odoo, "hr.salary.rule", [("code", "=", "PRIME_ANC")])
    comp = odoo.search_read("ir.model.data", [("module", "=", "hr_payroll"), ("name", "=", "COMP")], ["res_id"])[0]["res_id"]
    odoo.call("hr.salary.rule", "write", ids=[rule], vals={"category_id": comp})

    # 3) Prêt de 300 000 F en 6 mensualités de 50 000, mais enregistré avec une durée illimitée.
    bamba = _one(odoo, "hr.employee", [("name", "=", "Théodore Bamba")])
    kind = _one(odoo, "hr.payslip.input.type", [("code", "=", "ATTACH_SALARY")])
    start, end = _month(date.today())
    odoo.call(
        "hr.salary.attachment",
        "create",
        vals_list=[
            {
                "description": "Remboursement prêt",
                "employee_ids": [(6, 0, [bamba])],
                "other_input_type_id": kind,
                "duration_type": "unlimited",
                "monthly_amount": 50000,
                "date_start": start.isoformat(),
            }
        ],
    )

    # Lot du mois : cinq bulletins sur six (Mme Zadi absente).
    run = odoo.call(
        "hr.payslip.run",
        "create",
        vals_list=[{"name": "Paie du mois", "date_start": start.isoformat(), "date_end": end.isoformat()}],
    )[0]
    others = [e["id"] for e in odoo.search_read("hr.employee", [("name", "!=", "Rosine Zadi")], ["id"])]
    odoo.call("hr.payslip.run", "generate_payslips", ids=[run], employee_ids=others)
