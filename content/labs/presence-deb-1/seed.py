"""État initial : un pointage de sortie oublié. Les dates sont relatives à aujourd'hui (UTC = Abidjan)."""

from datetime import date, timedelta


def _day(days_ago):
    d = date.today() - timedelta(days=days_ago)
    while d.weekday() > 4:
        d -= timedelta(days=1)
    return d


def seed(odoo):
    awa = odoo.search_read("hr.employee", [("name", "=", "Awa Sidibé")], ["id"])[0]["id"]
    d = _day(2)
    odoo.call("hr.attendance", "create", vals_list=[{"employee_id": awa, "check_in": f"{d} 08:00:00"}])
