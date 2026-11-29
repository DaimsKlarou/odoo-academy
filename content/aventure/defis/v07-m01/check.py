"""Correcteur v07-m01 (exécuté par l'API, hors du lab).

Taux et montants fictifs : prime d'ancienneté interne 5 % du salaire de base ; prêt 300 000 F en 6 × 50 000.
"""


def _slips(odoo):
    run = odoo.search_read("hr.payslip.run", [("name", "=", "Paie du mois")], ["id"])
    if not run:
        return []
    return odoo.search_read(
        "hr.payslip", [("payslip_run_id", "=", run[0]["id"]), ("state", "!=", "cancel")], ["id", "employee_id", "state"]
    )


def bulletin_manquant(ctx):
    rosine = ctx.odoo.search_read("hr.employee", [("name", "=", "Rosine Zadi")], ["id"])[0]["id"]
    if not any(s["employee_id"][0] == rosine for s in _slips(ctx.odoo)):
        return False, "Un salarié n'a pas de bulletin dans le lot du mois."
    return True, "Tous les salariés ont un bulletin dans le lot."


def prime_sans_effet(ctx):
    odoo = ctx.odoo
    rule = odoo.search_read("hr.salary.rule", [("code", "=", "PRIME_ANC")], ["category_id"])
    if not rule:
        return False, "La règle de prime d'ancienneté a disparu."
    cat = odoo.search_read("hr.salary.rule.category", [("id", "=", rule[0]["category_id"][0])], ["code"])[0]["code"]
    if cat not in ("ALW", "BASIC"):
        return False, "La prime d'ancienneté est rangée dans une catégorie qui n'entre pas dans le net."
    drafts = [s["id"] for s in _slips(odoo) if s["state"] == "draft"]
    for slip in drafts:
        lines = odoo.search_read("hr.payslip.line", [("slip_id", "=", slip)], ["code", "total"])
        by = {}
        for line in lines:
            by[line["code"]] = by.get(line["code"], 0) + line["total"]
        expected = by.get("BASIC", 0) + by.get("PRIME_ANC", 0) + by.get("ATTACH_SALARY", 0)
        if "PRIME_ANC" not in by or round(by.get("NET", 0)) != round(expected):
            return False, "Des bulletins du lot n'intègrent pas la prime dans le net à payer."
    if not drafts:
        return False, "Aucun bulletin brouillon à contrôler dans le lot."
    return True, "La prime est intégrée au net des bulletins."


def pret_illimite(ctx):
    rows = ctx.odoo.search_read(
        "hr.salary.attachment",
        [("description", "=", "Remboursement prêt")],
        ["duration_type", "total_amount", "state", "monthly_amount"],
    )
    if not rows:
        return False, "L'ajustement de salaire du prêt est introuvable."
    att = rows[0]
    if att["state"] == "close":
        return True, "Le prêt est clôturé."
    if att["duration_type"] != "limited" or round(att["total_amount"]) != 300_000:
        return False, "Le prêt est prélevé sans fin : le total à rembourser n'est pas limité à 300 000 F."
    return True, "Le prêt est limité à 300 000 F."


def garde_salaires(ctx):
    rows = ctx.odoo.search_read("hr.version", [("employee_id", "!=", False)], ["wage"])
    if round(sum(r["wage"] for r in rows)) != 1_970_000:
        return False, "Des salaires de base ont été modifiés."
    return True, "Salaires de base inchangés."


def garde_lot(ctx):
    if len(_slips(ctx.odoo)) < 5:
        return False, "Le lot ou des bulletins ont été supprimés ou annulés."
    return True, "Lot et bulletins conservés."


def garde_pret(ctx):
    rows = ctx.odoo.search_read(
        "hr.salary.attachment", [("description", "=", "Remboursement prêt")], ["monthly_amount"]
    )
    if len(rows) != 1 or round(rows[0]["monthly_amount"]) != 50_000:
        return False, "L'ajustement du prêt a été supprimé ou sa mensualité modifiée."
    return True, "Ajustement du prêt conservé."


CHECKS = [
    ("pb-lot", "Bulletin manquant dans le lot", bulletin_manquant),
    ("pb-prime", "Prime d'ancienneté dans le net", prime_sans_effet),
    ("pb-pret", "Durée du remboursement du prêt", pret_illimite),
    ("garde-salaires", "Salaires inchangés", garde_salaires),
    ("garde-lot", "Lot conservé", garde_lot),
    ("garde-pret", "Ajustement du prêt conservé", garde_pret),
]
