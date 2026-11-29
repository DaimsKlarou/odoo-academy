"""Scénario v06-m01 : calendrier erroné pour une employée, allocation de congés excessive, demandes sans valideur."""
from datetime import date, timedelta


def _one(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def seed(odoo):
    # 1) Mme Sidibé est rattachée au calendrier 45 h.
    awa = _one(odoo, "hr.employee", [("name", "=", "Awa Sidibé")])
    cal45 = _one(odoo, "resource.calendar", [("name", "=", "Entrepôt 45 h")])
    odoo.call("hr.employee", "write", ids=[awa], vals={"resource_calendar_id": cal45})

    # 2) Konan Assi (6 mois d'ancienneté) a reçu 24 jours au lieu de 12.
    konan = _one(odoo, "hr.employee", [("name", "=", "Konan Assi")])
    conge = _one(odoo, "hr.leave.type", [("name", "ilike", "Congé payé")])
    alloc = odoo.call(
        "hr.leave.allocation",
        "create",
        vals_list=[
            {"name": "Droit annuel", "employee_id": konan, "holiday_status_id": conge, "number_of_days": 24,
             "date_from": date.today().replace(month=1, day=1).isoformat()}
        ],
    )[0]
    odoo.call("hr.leave.allocation", "action_approve", ids=[alloc])

    # 3) Une demande en attente, et plus aucun responsable à notifier pour ce type de congé.
    estelle = _one(odoo, "hr.employee", [("name", "=", "Estelle Kobenan")])
    start = date.today() + timedelta(days=21)
    start -= timedelta(days=start.weekday())  # lundi
    odoo.call(
        "hr.leave",
        "create",
        vals_list=[
            {"employee_id": estelle, "holiday_status_id": conge, "request_date_from": start.isoformat(),
             "request_date_to": (start + timedelta(days=2)).isoformat()}
        ],
    )
    odoo.call("hr.leave.type", "write", ids=[conge], vals={"responsible_ids": [(5, 0, 0)]})
