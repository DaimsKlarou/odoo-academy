"""Correcteur du lab paie-deb-1 (exécuté par l'API, hors du lab). Montants fictifs, taux internes non officiels."""


def _run(ctx):
    runs = ctx.odoo.search_read("hr.payslip.run", [("name", "=", "Paie du mois")], ["id"])
    return runs[0]["id"] if runs else None


def _slips(ctx, name=None):
    run = _run(ctx)
    if not run:
        return []
    domain = [("payslip_run_id", "=", run)]
    if name:
        domain.append(("employee_id.name", "=", name))
    return ctx.odoo.search_read("hr.payslip", domain, ["id", "employee_id", "state"], order="id")


def _line(ctx, slip_id, code):
    lines = ctx.odoo.search_read("hr.payslip.line", [("slip_id", "=", slip_id), ("code", "=", code)], ["total"])
    return lines[0]["total"] if lines else None


def _live(slips):
    return [s for s in slips if s["state"] != "cancel"]


def salaire_aka(ctx):
    slips = _live(_slips(ctx, "Sylvie Aka"))
    if len(slips) != 1:
        return False, "Il doit rester exactement un bulletin actif pour Mme Aka."
    basic = _line(ctx, slips[0]["id"], "BASIC")
    if basic is None or round(basic) != 540_000:
        return False, f"Le bulletin de Mme Aka affiche un salaire de base de {basic or 0:,.0f} F au lieu de 540 000 F (pensez à recalculer)."
    return True, "Bulletin de Mme Aka calculé sur 540 000 F."


def avance_ouattara(ctx):
    atts = ctx.odoo.search_read(
        "hr.salary.attachment",
        [("employee_ids.name", "=", "Cédric Ouattara")],
        ["monthly_amount", "total_amount", "duration_type"],
    )
    ok = [a for a in atts if round(a["monthly_amount"]) == 10_000 and round(a["total_amount"]) == 30_000]
    if not ok:
        return False, "Aucun ajustement de salaire de 30 000 F en mensualités de 10 000 F pour M. Ouattara."
    slips = _live(_slips(ctx, "Cédric Ouattara"))
    if len(slips) != 1:
        return False, "Il doit rester un bulletin actif pour M. Ouattara."
    lines = ctx.odoo.search_read("hr.payslip.line", [("slip_id", "=", slips[0]["id"]), ("code", "=", "ATTACH_SALARY")], ["total"])
    if not lines or round(abs(lines[0]["total"])) != 10_000:
        return False, "La retenue de 10 000 F n'apparaît pas sur le bulletin (recalculez-le après avoir saisi l'ajustement)."
    return True, "Avance enregistrée et retenue de 10 000 F sur le bulletin."


def doublon_bamba(ctx):
    slips = _slips(ctx, "Théodore Bamba")
    if len(_live(slips)) != 1:
        return False, "Il doit rester exactement un bulletin actif (non annulé) pour M. Bamba."
    return True, "Un seul bulletin actif pour M. Bamba."


def bulletins_valides(ctx):
    slips = _live(_slips(ctx))
    if len(slips) < 6:
        return False, "Le lot doit contenir les bulletins des six salariés."
    pending = [s for s in slips if s["state"] not in ("validated", "paid")]
    if pending:
        return False, f"{len(pending)} bulletin(s) ne sont pas encore validés."
    return True, "Tous les bulletins du lot sont validés."


def bulletins_payes(ctx):
    slips = _live(_slips(ctx))
    if len(slips) < 6 or any(s["state"] != "paid" for s in slips):
        return False, "Tous les bulletins actifs du lot doivent être marqués comme payés."
    return True, "Bulletins payés."


def garde_six_salaries(ctx):
    names = {s["employee_id"][1] for s in _slips(ctx)}
    if len(names) < 6:
        return False, "Des bulletins ont été supprimés : les six salariés doivent figurer dans le lot."
    return True, "Les six salariés figurent dans le lot."


def garde_regles(ctx):
    rule = ctx.odoo.search_read("hr.salary.rule", [("code", "=", "PRIME_ANC")], ["amount_python_compute"])
    if not rule or "0.05" not in (rule[0]["amount_python_compute"] or ""):
        return False, "La règle « Prime d'ancienneté » paramétrée par l'entreprise a été modifiée."
    return True, "Règles de calcul intactes."


CHECKS = [
    ("salaire-aka", "Salaire de Mme Aka à 540 000 F sur son bulletin", salaire_aka),
    ("avance", "Avance de M. Ouattara retenue sur son bulletin", avance_ouattara),
    ("doublon", "Doublon de M. Bamba annulé", doublon_bamba),
    ("validation", "Bulletins du lot validés", bulletins_valides),
    ("paiement", "Bulletins du lot payés", bulletins_payes),
    ("garde-salaries", "Les six salariés figurent dans le lot", garde_six_salaries),
    ("garde-regles", "Règles de calcul non modifiées", garde_regles),
]
