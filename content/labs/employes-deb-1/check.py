"""Correcteur du lab employes-deb-1 (exécuté par l'API, hors du lab)."""


def _emp(ctx, name, fields, active=True):
    rows = ctx.odoo.search_read(
        "hr.employee", [("name", "=", name), ("active", "in", [True, False] if active is None else [active])], fields
    )
    return rows[0] if rows else None


def departement(ctx):
    rows = ctx.odoo.search_read("hr.department", [("name", "ilike", "Maintenance")], ["manager_id"])
    if not rows:
        return False, "Le département « Maintenance » n'existe pas."
    if not any("Yves Gnagne" in str(r["manager_id"]) for r in rows):
        return False, "Le département existe mais Yves Gnagne n'en est pas le responsable."
    return True, "Département Maintenance dirigé par Yves Gnagne."


def poste(ctx):
    if not ctx.odoo.search_read("hr.job", [("name", "ilike", "Technicien de maintenance")], ["id"]):
        return False, "Le poste « Technicien de maintenance » n'existe pas."
    return True, "Poste créé."


def fiche_salif(ctx):
    e = _emp(ctx, "Salif Koffi", ["department_id", "job_id", "parent_id"], None)
    if not e:
        return False, "La fiche de Salif Koffi a disparu."
    missing = []
    if "Maintenance" not in str(e["department_id"]):
        missing.append("département Maintenance")
    if "Technicien de maintenance" not in str(e["job_id"]):
        missing.append("poste Technicien de maintenance")
    if "Yves Gnagne" not in str(e["parent_id"]):
        missing.append("responsable Yves Gnagne")
    if missing:
        return False, "Fiche de Salif Koffi incomplète : " + ", ".join(missing) + "."
    return True, "Fiche de Salif Koffi complète."


def manager_konan(ctx):
    e = _emp(ctx, "Konan Assi", ["parent_id"], None)
    if not e or "Yves Gnagne" not in str(e["parent_id"]):
        return False, "Konan Assi dépend toujours d'un autre responsable."
    return True, "Konan Assi rattaché à Yves Gnagne."


def email_awa(ctx):
    e = _emp(ctx, "Awa Sidibé", ["work_email"], None)
    if not e or (e["work_email"] or "").strip().lower() != "awa.sidibe@logistique-lagune.example":
        return False, "L'e-mail professionnel d'Awa Sidibé n'est pas renseigné correctement."
    return True, "E-mail renseigné."


def depart_estelle(ctx):
    e = _emp(ctx, "Estelle Kobenan", ["active"], None)
    if not e:
        return False, "La fiche d'Estelle Kobenan a été supprimée : l'historique est perdu. Il fallait l'archiver."
    if e["active"]:
        return False, "Estelle Kobenan est toujours active dans la liste des employés."
    return True, "Fiche archivée, historique conservé."


def garde_equipe(ctx):
    rows = ctx.odoo.search_read(
        "hr.employee", [("name", "in", ["Awa Sidibé", "Yves Gnagne", "Konan Assi", "Nadège Tano"])], ["name"]
    )
    if len(rows) < 4:
        return False, "Des fiches d'employés en poste ont été archivées ou supprimées."
    return True, "Les employés en poste sont intacts."


CHECKS = [
    ("departement", "Département Maintenance dirigé par Yves Gnagne", departement),
    ("poste", "Poste Technicien de maintenance", poste),
    ("fiche-salif", "Fiche de Salif Koffi complète", fiche_salif),
    ("manager-konan", "Konan Assi rattaché à Yves Gnagne", manager_konan),
    ("email-awa", "E-mail professionnel d'Awa Sidibé", email_awa),
    ("depart", "Départ d'Estelle Kobenan archivé, pas supprimé", depart_estelle),
    ("garde-equipe", "Employés en poste intacts", garde_equipe),
]
