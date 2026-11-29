"""Correcteur v06-m01 (exécuté par l'API, hors du lab)."""


def _emp(odoo, name, fields=("id",)):
    return odoo.search_read("hr.employee", [("name", "=", name)], list(fields))[0]


def calendrier(ctx):
    awa = _emp(ctx.odoo, "Awa Sidibé", ["resource_calendar_id"])
    cal = ctx.odoo.search_read("resource.calendar", [("id", "=", awa["resource_calendar_id"][0])], ["hours_per_week"])[0]
    if round(cal["hours_per_week"]) != 40:
        return False, f"Les heures théoriques de Mme Sidibé sont de {cal['hours_per_week']:.0f} h par semaine au lieu de 40 h."
    return True, "Mme Sidibé est sur un calendrier de 40 h."


def allocation(ctx):
    konan = _emp(ctx.odoo, "Konan Assi")["id"]
    allocs = ctx.odoo.search_read(
        "hr.leave.allocation",
        [("employee_id", "=", konan), ("holiday_status_id.name", "ilike", "Congé payé"), ("state", "=", "validate")],
        ["number_of_days"],
    )
    total = round(sum(a["number_of_days"] for a in allocs), 2)
    if total != 12:
        return False, f"Le solde de congés payés de Konan Assi est de {total:g} jours au lieu de 12 (2 jours par mois travaillé)."
    return True, "Le solde de congés de Konan Assi correspond à son ancienneté."


def valideur(ctx):
    conge = ctx.odoo.search_read(
        "hr.leave.type", [("name", "ilike", "Congé payé")], ["responsible_ids", "leave_validation_type"]
    )[0]
    if conge["leave_validation_type"] == "no_validation":
        return False, "Les demandes de congés payés ne sont plus soumises à validation."
    if conge["leave_validation_type"] in ("hr", "both") and not conge["responsible_ids"]:
        return False, "Personne n'est averti des demandes de congés payés."
    return True, "Un responsable est averti des demandes de congés."


def garde_calendrier_entrepot(ctx):
    cal = ctx.odoo.search_read("resource.calendar", [("name", "=", "Entrepôt 45 h")], ["hours_per_week"])
    yves = _emp(ctx.odoo, "Yves Gnagne", ["resource_calendar_id"])
    if not cal or round(cal[0]["hours_per_week"]) != 45 or yves["resource_calendar_id"][0] != cal[0]["id"]:
        return False, "Le calendrier d'entrepôt ou l'équipe qui l'utilise a été modifié."
    return True, "Le calendrier d'entrepôt et son équipe sont intacts."


def garde_conges(ctx):
    odoo = ctx.odoo
    estelle = _emp(odoo, "Estelle Kobenan")["id"]
    leaves = odoo.search_read("hr.leave", [("employee_id", "=", estelle)], ["state"])
    if not leaves or any(leave["state"] == "refuse" for leave in leaves):
        return False, "La demande de congés d'Estelle a été supprimée ou refusée."
    awa = _emp(odoo, "Awa Sidibé")["id"]
    other = odoo.search_read(
        "hr.leave.allocation",
        [("employee_id", "=", awa), ("state", "=", "validate")],
        ["number_of_days"],
    )
    if round(sum(a["number_of_days"] for a in other)) != 24:
        return False, "Les allocations d'autres employés ont été modifiées."
    return True, "Demandes et allocations des autres employés intactes."


CHECKS = [
    ("pb-calendrier", "Heures théoriques de l'employée", calendrier),
    ("pb-allocation", "Solde de congés de l'employé", allocation),
    ("pb-valideur", "Notification des demandes de congés", valideur),
    ("garde-calendrier", "Calendrier d'entrepôt intact", garde_calendrier_entrepot),
    ("garde-conges", "Demandes et allocations conservées", garde_conges),
]
