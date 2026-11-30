"""Bonne réalisation de paie-deb-1."""
from datetime import date


def solve(odoo):
    run = odoo.search_read("hr.payslip.run", [("name", "=", "Paie du mois")], ["id"])[0]["id"]

    def slips(name):
        return odoo.search_read("hr.payslip", [("employee_id.name", "=", name), ("payslip_run_id", "=", run)], ["id"], order="id")

    # 1) Augmentation de Mme Aka.
    aka = odoo.search_read("hr.employee", [("name", "=", "Sylvie Aka")], ["id", "version_id"])[0]
    odoo.call("hr.version", "write", ids=[aka["version_id"][0]], vals={"wage": 540000})
    odoo.call("hr.payslip", "compute_sheet", ids=[s["id"] for s in slips("Sylvie Aka")])

    # 2) Avance de M. Ouattara.
    ouattara = odoo.search_read("hr.employee", [("name", "=", "Cédric Ouattara")], ["id"])[0]["id"]
    kind = odoo.search_read("hr.payslip.input.type", [("code", "=", "ATTACH_SALARY")], ["id"])[0]["id"]
    odoo.call(
        "hr.salary.attachment",
        "create",
        vals_list=[
            {
                "description": "Avance sur salaire",
                "employee_ids": [(6, 0, [ouattara])],
                "other_input_type_id": kind,
                "duration_type": "limited",
                "monthly_amount": 10000,
                "total_amount": 30000,
                "date_start": date.today().replace(day=1).isoformat(),
            }
        ],
    )
    # Le bulletin déjà généré ne reprend pas l'ajustement tout seul : on saisit la ligne dans « Autres entrées », puis on recalcule.
    slip = slips("Cédric Ouattara")[0]["id"]
    odoo.call(
        "hr.payslip",
        "write",
        ids=[slip],
        vals={"input_line_ids": [(0, 0, {"name": "Avance sur salaire", "amount": 10000, "input_type_id": kind})]},
    )
    odoo.call("hr.payslip", "compute_sheet", ids=[slip])

    # 3) Doublon de M. Bamba : on annule le dernier bulletin.
    odoo.call("hr.payslip", "action_payslip_cancel", ids=[slips("Théodore Bamba")[-1]["id"]])

    # 4) Validation puis 5) paiement.
    odoo.call("hr.payslip.run", "action_validate", ids=[run])
    live = odoo.search_read("hr.payslip", [("payslip_run_id", "=", run), ("state", "=", "validated")], ["id"])
    odoo.call("hr.payslip", "action_payslip_paid", ids=[s["id"] for s in live])
