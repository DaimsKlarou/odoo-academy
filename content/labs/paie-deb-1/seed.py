"""État initial : lot « Paie du mois » en brouillon pour six salariés, avec un doublon. Données fictives."""
from datetime import date, timedelta


def _month(today):
    start = today.replace(day=1)
    end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return start, end


def seed(odoo):
    start, end = _month(date.today())
    run = odoo.call(
        "hr.payslip.run",
        "create",
        vals_list=[{"name": "Paie du mois", "date_start": start.isoformat(), "date_end": end.isoformat()}],
    )[0]
    employees = [e["id"] for e in odoo.search_read("hr.employee", [], ["id"])]
    odoo.call("hr.payslip.run", "generate_payslips", ids=[run], employee_ids=employees)

    # Doublon : un second bulletin pour M. Bamba dans le même lot.
    bamba = odoo.search_read("hr.employee", [("name", "=", "Théodore Bamba")], ["id"])[0]["id"]
    existing = odoo.search_read("hr.payslip", [("employee_id", "=", bamba), ("payslip_run_id", "=", run)], ["id"])[0]["id"]
    row = odoo.search_read("hr.payslip", [("id", "=", existing)], ["version_id", "struct_id"])[0]
    dup = odoo.call(
        "hr.payslip",
        "create",
        vals_list=[
            {
                "name": "Bulletin de Théodore Bamba",
                "employee_id": bamba,
                "version_id": row["version_id"][0],
                "payslip_run_id": run,
                "date_from": start.isoformat(),
                "date_to": end.isoformat(),
            }
        ],
    )[0]
    odoo.call("hr.payslip", "compute_sheet", ids=[dup])
