"""Bonne correction de v06-m01."""


def solve(odoo):
    awa = odoo.search_read("hr.employee", [("name", "=", "Awa Sidibé")], ["id"])[0]["id"]
    cal40 = odoo.search_read("resource.calendar", [("name", "=", "Bureau 40 h")], ["id"])[0]["id"]
    odoo.call("hr.employee", "write", ids=[awa], vals={"resource_calendar_id": cal40})

    konan = odoo.search_read("hr.employee", [("name", "=", "Konan Assi")], ["id"])[0]["id"]
    alloc = odoo.search_read(
        "hr.leave.allocation", [("employee_id", "=", konan), ("holiday_status_id.name", "ilike", "Congé payé")], ["id"]
    )[0]["id"]
    odoo.call("hr.leave.allocation", "write", ids=[alloc], vals={"number_of_days": 12})

    valideur = odoo.search_read("res.users", [("login", "=", "rh.valideur")], ["id"])[0]["id"]
    conge = odoo.search_read("hr.leave.type", [("name", "ilike", "Congé payé")], ["id"])[0]["id"]
    odoo.call("hr.leave.type", "write", ids=[conge], vals={"responsible_ids": [(6, 0, [valideur])]})
