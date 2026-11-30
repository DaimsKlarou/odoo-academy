"""Bonne résolution de conges-deb-1."""

from datetime import date


def _id(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def _leave(odoo, name):
    return _id(odoo, "hr.leave", [("employee_id.name", "=", name)])


def solve(odoo):
    paid = _id(odoo, "hr.leave.type", [("name", "ilike", "Congé payé")])
    konan = _id(odoo, "hr.employee", [("name", "=", "Konan Assi")])
    alloc = odoo.call(
        "hr.leave.allocation",
        "create",
        vals_list=[
            {"name": "Droit annuel", "employee_id": konan, "holiday_status_id": paid, "number_of_days": 12,
             "date_from": date.today().replace(month=1, day=1).isoformat()}
        ],
    )[0]
    odoo.call("hr.leave.allocation", "action_approve", ids=[alloc])
    odoo.call("hr.leave", "action_approve", ids=[_leave(odoo, "Awa Sidibé")])
    odoo.call("hr.leave", "action_refuse", ids=[_leave(odoo, "Yves Gnagne")])
    odoo.call("hr.leave", "action_refuse", ids=[_leave(odoo, "Estelle Kobenan")])
    year = date.today().year if date.today() <= date(date.today().year, 12, 25) else date.today().year + 1
    odoo.call(
        "resource.calendar.leaves",
        "create",
        vals_list=[{"name": "Noël", "date_from": f"{year}-12-25 00:00:00", "date_to": f"{year}-12-25 23:59:59"}],
    )
    odoo.call("hr.leave.type", "create", vals_list=[{"name": "Permission exceptionnelle", "requires_allocation": False,
                                                       "leave_validation_type": "hr"}])
