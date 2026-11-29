"""Bonne correction de v07-m01."""


def solve(odoo):
    # 1) Employée sans structure : on la renseigne, puis on génère son bulletin dans le lot.
    rosine = odoo.search_read("hr.employee", [("name", "=", "Rosine Zadi")], ["id"])[0]["id"]
    version = odoo.search_read("hr.version", [("employee_id", "=", rosine)], ["id"])[0]["id"]
    stype = odoo.search_read("ir.model.data", [("module", "=", "hr"), ("name", "=", "structure_type_employee")], ["res_id"])[0]["res_id"]
    odoo.call("hr.version", "write", ids=[version], vals={"structure_type_id": stype})
    run = odoo.search_read("hr.payslip.run", [("name", "=", "Paie du mois")], ["id"])[0]["id"]
    odoo.call("hr.payslip.run", "generate_payslips", ids=[run], employee_ids=[rosine])

    # 2) Prime : catégorie « Allocation », puis recalcul des bulletins brouillons.
    rule = odoo.search_read("hr.salary.rule", [("code", "=", "PRIME_ANC")], ["id"])[0]["id"]
    alw = odoo.search_read("ir.model.data", [("module", "=", "hr_payroll"), ("name", "=", "ALW")], ["res_id"])[0]["res_id"]
    odoo.call("hr.salary.rule", "write", ids=[rule], vals={"category_id": alw})
    slips = [s["id"] for s in odoo.search_read("hr.payslip", [("payslip_run_id", "=", run), ("state", "=", "draft")], ["id"])]
    odoo.call("hr.payslip", "compute_sheet", ids=slips)

    # 3) Prêt : durée limitée, total 300 000 F.
    att = odoo.search_read("hr.salary.attachment", [("description", "=", "Remboursement prêt")], ["id"])[0]["id"]
    odoo.call("hr.salary.attachment", "write", ids=[att], vals={"duration_type": "limited", "total_amount": 300000})
