"""État initial : trois demandes de congé en attente et un congé validé. Les dates sont relatives à aujourd'hui."""

from datetime import date, timedelta


def _monday(offset_weeks):
    today = date.today()
    return today - timedelta(days=today.weekday()) + timedelta(weeks=offset_weeks)


def _id(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def _leave(odoo, employee, status, start, days):
    end = start + timedelta(days=days - 1)
    return odoo.call(
        "hr.leave",
        "create",
        vals_list=[
            {
                "employee_id": employee,
                "holiday_status_id": status,
                "request_date_from": start.isoformat(),
                "request_date_to": end.isoformat(),
            }
        ],
    )[0]


def seed(odoo):
    paid = _id(odoo, "hr.leave.type", [("name", "ilike", "Congé payé")])
    emp = {n: _id(odoo, "hr.employee", [("name", "=", n)]) for n in ("Awa Sidibé", "Yves Gnagne", "Estelle Kobenan")}
    _leave(odoo, emp["Awa Sidibé"], paid, _monday(3), 3)
    _leave(odoo, emp["Yves Gnagne"], paid, _monday(5), 5)
    approved = _leave(odoo, emp["Estelle Kobenan"], paid, _monday(7), 2)
    odoo.call("hr.leave", "action_approve", ids=[approved])
