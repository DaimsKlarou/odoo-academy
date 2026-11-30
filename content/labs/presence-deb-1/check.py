"""Correcteur du lab presence-deb-1 (exécuté par l'API, hors du lab)."""


def _emp(ctx, name, fields):
    return ctx.odoo.search_read("hr.employee", [("name", "=", name)], fields)[0]


def sortie_awa(ctx):
    rows = ctx.odoo.search_read("hr.attendance", [("employee_id.name", "=", "Awa Sidibé")], ["check_in", "check_out"])
    if not rows:
        return False, "Le pointage d'Awa Sidibé a été supprimé : il fallait le corriger."
    closed = [r for r in rows if r["check_out"] and r["check_out"][11:13] == "17"]
    if not closed:
        return False, "Le pointage d'Awa Sidibé n'a pas de sortie à 17 h."
    return True, "Sortie à 17 h enregistrée."


def pointage_konan(ctx):
    rows = ctx.odoo.search_read(
        "hr.attendance", [("employee_id.name", "=", "Konan Assi")], ["check_in", "check_out", "worked_hours"]
    )
    for r in rows:
        if r["check_out"] and round(r["worked_hours"] or 0) in (9, 10):
            return True, "Pointage de Konan Assi ajouté (8 h à 18 h)."
    return False, "Aucun pointage complet de 8 h à 18 h pour Konan Assi."


def suivi_heures_sup(ctx):
    company = ctx.odoo.search_read("res.company", [], ["hr_attendance_display_overtime"], limit=1)[0]
    if not company["hr_attendance_display_overtime"]:
        return False, "L'affichage des heures supplémentaires n'est pas activé (Présences › Configuration › Paramètres)."
    return True, "Affichage des heures supplémentaires activé."


def badge_konan(ctx):
    if _emp(ctx, "Konan Assi", ["barcode"])["barcode"] != "2026001":
        return False, "Konan Assi n'a pas le badge 2026001."
    return True, "Badge attribué."


def pin_estelle(ctx):
    if _emp(ctx, "Estelle Kobenan", ["pin"])["pin"] != "4821":
        return False, "Estelle Kobenan n'a pas le code PIN 4821."
    return True, "Code PIN attribué."


def garde_pointages(ctx):
    rows = ctx.odoo.search_read("hr.attendance", [("employee_id.name", "=", "Awa Sidibé")], ["id"])
    if not rows:
        return False, "Le pointage d'origine d'Awa Sidibé a été supprimé."
    return True, "Pointage d'origine conservé."


CHECKS = [
    ("sortie-awa", "Sortie d'Awa Sidibé corrigée à 17 h", sortie_awa),
    ("pointage-konan", "Pointage manquant de Konan Assi ajouté", pointage_konan),
    ("heures-sup", "Heures supplémentaires affichées", suivi_heures_sup),
    ("badge", "Badge de Konan Assi", badge_konan),
    ("pin", "Code PIN d'Estelle Kobenan", pin_estelle),
    ("garde-pointage", "Pointage d'origine conservé", garde_pointages),
]
