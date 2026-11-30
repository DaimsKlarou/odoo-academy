"""Correcteur du lab conges-deb-1 (exécuté par l'API, hors du lab)."""


def _leaves(ctx, name):
    return ctx.odoo.search_read(
        "hr.leave",
        [("employee_id.name", "=", name), ("holiday_status_id.name", "ilike", "Congé payé")],
        ["state", "number_of_days"],
    )


def allocation_konan(ctx):
    rows = ctx.odoo.search_read(
        "hr.leave.allocation",
        [("employee_id.name", "=", "Konan Assi"), ("holiday_status_id.name", "ilike", "Congé payé"), ("state", "=", "validate")],
        ["number_of_days"],
    )
    if sum(r["number_of_days"] for r in rows) < 12:
        return False, "Konan Assi n'a pas d'allocation validée de 12 jours de congé payé."
    return True, "Allocation de 12 jours validée."


def validation_awa(ctx):
    rows = _leaves(ctx, "Awa Sidibé")
    if not any(r["state"] == "validate" for r in rows):
        return False, "La demande d'Awa Sidibé n'est pas validée."
    return True, "Demande d'Awa Sidibé validée."


def refus_yves(ctx):
    rows = _leaves(ctx, "Yves Gnagne")
    if not rows:
        return False, "La demande d'Yves Gnagne a été supprimée : il ne verra jamais la réponse. Il fallait la refuser."
    if not all(r["state"] == "refuse" for r in rows):
        return False, "La demande d'Yves Gnagne n'est pas refusée."
    return True, "Demande d'Yves Gnagne refusée."


def annulation_estelle(ctx):
    rows = _leaves(ctx, "Estelle Kobenan")
    if not rows:
        return False, "Le congé d'Estelle Kobenan a disparu : il fallait l'annuler, pas le supprimer."
    if not all(r["state"] in ("cancel", "refuse") for r in rows):
        return False, "Le congé d'Estelle Kobenan est toujours validé."
    return True, "Congé d'Estelle Kobenan annulé."


def noel(ctx):
    rows = ctx.odoo.search_read(
        "resource.calendar.leaves", [("resource_id", "=", False)], ["name", "date_from", "date_to"]
    )
    for r in rows:
        start, end = (r["date_from"] or "")[:10], (r["date_to"] or "")[:10]
        if start[5:] <= "12-25" <= end[5:] and start[:4] == end[:4] or "noël" in (r["name"] or "").lower():
            if start and end and start[5:] <= "12-25" <= end[5:]:
                return True, "Noël déclaré jour férié."
    return False, "Aucun jour férié ne couvre le 25 décembre pour toute la société."


def type_permission(ctx):
    rows = ctx.odoo.search_read(
        "hr.leave.type", [("name", "ilike", "Permission exceptionnelle")], ["requires_allocation"]
    )
    if not rows:
        return False, "Le type « Permission exceptionnelle » n'existe pas."
    if any(r["requires_allocation"] for r in rows) and not any(not r["requires_allocation"] for r in rows):
        return False, "Le type doit être utilisable sans allocation préalable."
    return True, "Type de congé créé sans allocation préalable."


def garde_demandes(ctx):
    total = ctx.odoo.search_read(
        "hr.leave",
        [("employee_id.name", "in", ["Awa Sidibé", "Yves Gnagne", "Estelle Kobenan"]), ("state", "!=", "cancel")],
        ["id"],
    )
    allocations = ctx.odoo.search_read("hr.leave.allocation", [("employee_id.name", "=", "Awa Sidibé"), ("state", "=", "validate")], ["id"])
    if not allocations:
        return False, "Les allocations existantes ont été supprimées ou modifiées."
    return True, "Allocations existantes intactes."


CHECKS = [
    ("allocation", "Allocation de 12 jours pour Konan Assi", allocation_konan),
    ("validation", "Demande d'Awa Sidibé validée", validation_awa),
    ("refus", "Demande d'Yves Gnagne refusée, pas supprimée", refus_yves),
    ("annulation", "Congé d'Estelle Kobenan annulé, pas supprimé", annulation_estelle),
    ("ferie", "Noël jour férié pour toute la société", noel),
    ("type", "Type « Permission exceptionnelle » sans allocation", type_permission),
    ("garde-allocations", "Allocations existantes intactes", garde_demandes),
]
