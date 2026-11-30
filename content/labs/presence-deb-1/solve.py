"""Bonne résolution de presence-deb-1."""

from datetime import date, timedelta


def _emp(odoo, name):
    return odoo.search_read("hr.employee", [("name", "=", name)], ["id"])[0]["id"]


def solve(odoo):
    awa = odoo.search_read("hr.attendance", [("employee_id.name", "=", "Awa Sidibé")], ["id", "check_in"])[0]
    odoo.call("hr.attendance", "write", ids=[awa["id"]], vals={"check_out": awa["check_in"][:10] + " 17:00:00"})
    today = date.today()
    tuesday = today - timedelta(days=today.weekday()) - timedelta(days=6)
    konan = _emp(odoo, "Konan Assi")
    odoo.call("hr.attendance", "create", vals_list=[{"employee_id": konan, "check_in": f"{tuesday} 08:00:00", "check_out": f"{tuesday} 18:00:00"}])
    company = odoo.search_read("res.company", [], ["id"], limit=1)[0]["id"]
    odoo.call("res.company", "write", ids=[company], vals={"hr_attendance_display_overtime": True})
    odoo.call("hr.employee", "write", ids=[konan], vals={"barcode": "2026001"})
    odoo.call("hr.employee", "write", ids=[_emp(odoo, "Estelle Kobenan")], vals={"pin": "4821"})
