"""Correcteur du lab maintenance-deb-1 (exécuté par l'API, hors du lab).

Le nouveau pétrin (PS-2217), son graissage mensuel, la panne du four, le doublon, la chambre de pousse et l'arrêt du
poste Cuisson le 8 juin 2027 de 8 h à 14 h. Abidjan est à l'heure UTC : les heures se comparent telles quelles.
"""

EQUIPE = "Froid et cuisson"
PANNE = "Four rotatif 1 : ne chauffe plus"
DOUBLON = "Four froid !!!"
POUSSE = "Chambre de pousse : porte qui ferme mal"
ARRET = ("2027-06-08 08:00:00", "2027-06-08 14:00:00")


def _demandes(ctx, domaine):
    return ctx.odoo.search_read(
        "maintenance.request",
        domaine,
        [
            "name",
            "maintenance_team_id",
            "user_id",
            "priority",
            "stage_id",
            "done",
            "archive",
            "maintenance_type",
            "recurring_maintenance",
            "repeat_interval",
            "repeat_unit",
            "repeat_type",
            "schedule_date",
            "schedule_end",
            "request_date",
        ],
        order="id",
    )


def _nom(valeur):
    return valeur[1] if valeur else ""


def equipe(ctx):
    rows = ctx.odoo.search_read("maintenance.team", [("name", "=ilike", EQUIPE)], ["member_ids"])
    if not rows:
        return False, "L'équipe « Froid et cuisson » n'existe pas."
    membres = ctx.odoo.search_read("res.users", [("id", "in", rows[0]["member_ids"])], ["login"])
    if "desire.kacou" not in {m["login"] for m in membres}:
        return False, "M. Désiré Kacou n'est pas membre de l'équipe."
    return True, "Équipe créée, avec M. Kacou."


def _petrin(ctx):
    rows = ctx.odoo.search_read(
        "maintenance.equipment",
        [("serial_no", "=", "PS-2217")],
        ["name", "category_id", "effective_date", "workcenter_id", "maintenance_team_id", "technician_user_id"],
    )
    return rows[0] if rows else None


def petrin(ctx):
    p = _petrin(ctx)
    if not p:
        return False, "Aucun équipement ne porte le numéro de série PS-2217."
    ecarts = []
    if _nom(p["category_id"]) != "Pétrins":
        ecarts.append("la catégorie")
    if p["effective_date"] != "2026-03-15":
        ecarts.append("la date de mise en service (Date d'effet)")
    if _nom(p["workcenter_id"]) != "Pétrissage":
        ecarts.append("le poste de travail")
    if _nom(p["maintenance_team_id"]) != "Mécanique":
        ecarts.append("l'équipe de maintenance")
    if _nom(p["technician_user_id"]) != "Odile Tapé":
        ecarts.append("la technicienne")
    if ecarts:
        return False, f"Sur la fiche du pétrin, à revoir : {', '.join(ecarts)}."
    return True, "Pétrin spiral 2 complet."


def graissage(ctx):
    p = _petrin(ctx)
    if not p:
        return False, "Créez d'abord le Pétrin spiral 2."
    rows = _demandes(ctx, [("equipment_id", "=", p["id"]), ("archive", "=", False)])
    if not rows:
        return False, "Aucune intervention n'est prévue sur le Pétrin spiral 2."
    preventives = [r for r in rows if r["maintenance_type"] == "preventive"]
    if not preventives:
        return False, "Le graissage n'est pas une panne : revoyez le type de maintenance."
    r = preventives[0]
    if not r["recurring_maintenance"]:
        return False, "Après le premier graissage, rien ne préparera le suivant."
    if (r["repeat_interval"], r["repeat_unit"], r["repeat_type"]) != (1, "month", "forever"):
        return False, "Le graissage doit revenir tous les mois, sans date de fin."
    if (r["schedule_date"], r["schedule_end"]) != ("2027-06-07 08:00:00", "2027-06-07 10:00:00"):
        return False, "Le premier graissage n'est pas prévu le 7 juin 2027 de 8 h à 10 h."
    return True, "Graissage mensuel programmé à partir du 7 juin 2027."


def four(ctx):
    rows = _demandes(ctx, [("name", "=", PANNE)])
    if not rows:
        return False, "La demande de panne du four a disparu."
    r = rows[0]
    if r["done"]:
        return False, "Le four n'est pas réparé : sa demande ne doit pas être terminée."
    if r["archive"]:
        return False, "Cette demande décrit la panne : c'est l'autre qui est en trop."
    if _nom(r["maintenance_team_id"]).lower() != EQUIPE.lower():
        return False, "La panne du four n'est pas confiée à la bonne équipe."
    if _nom(r["user_id"]) != "Désiré Kacou":
        return False, "La panne du four n'a pas le bon responsable."
    if r["priority"] != "3":
        return False, "La panne du four n'est pas en priorité haute (trois étoiles)."
    premiere = ctx.odoo.search_read("maintenance.stage", [], ["id"], order="sequence, id", limit=1)[0]["id"]
    if r["stage_id"][0] == premiere:
        return False, "Rien ne montre que le travail sur le four a commencé : regardez l'étape."
    return True, "Panne du four prise en charge par M. Kacou."


def doublon(ctx):
    rows = _demandes(ctx, [("name", "=", DOUBLON)])
    if not rows:
        return False, "La demande en double a été supprimée : il fallait en garder la trace."
    if not rows[0]["archive"]:
        return False, "La demande « Four froid !!! » est toujours active."
    if rows[0]["done"]:
        return False, "Le doublon est marqué terminé : il comptera comme une panne. Il fallait seulement l'annuler."
    return True, "Doublon annulé, trace conservée."


def chambre(ctx):
    rows = _demandes(ctx, [("name", "=", POUSSE)])
    if not rows:
        return False, "La demande de la chambre de pousse a disparu."
    if rows[0]["archive"]:
        return False, "Une panne réparée se termine, elle ne s'annule pas."
    if not rows[0]["done"]:
        return False, "La demande de la chambre de pousse est encore ouverte."
    if _nom(rows[0]["stage_id"]) in ("Scrap", "Rebut"):
        return False, "L'étape choisie dit que la chambre de pousse est à jeter, alors qu'elle est réparée."
    return True, "Demande de la chambre de pousse terminée."


def blocage(ctx):
    conges = ctx.odoo.search_read(
        "resource.calendar.leaves",
        [
            ("resource_id.name", "=", "Cuisson"),
            ("date_from", "<", "2027-06-09 00:00:00"),
            ("date_to", ">", "2027-06-08 00:00:00"),
        ],
        ["date_from", "date_to"],
    )
    if (ARRET[0], ARRET[1]) in {(c["date_from"], c["date_to"]) for c in conges}:
        return True, "Poste Cuisson bloqué le 8 juin 2027 de 8 h à 14 h."
    if conges:
        return False, "Le poste Cuisson est bloqué le 8 juin, mais pas exactement de 8 h à 14 h."
    ouvertes = _demandes(
        ctx, [("schedule_date", ">=", "2027-06-08 00:00:00"), ("schedule_date", "<", "2027-06-09 00:00:00")]
    )
    if ouvertes:
        return False, "Une intervention est prévue le 8 juin 2027, mais elle ne bloque pas le poste Cuisson."
    return False, "Rien n'empêche de planifier un ordre de travail sur Cuisson le 8 juin 2027."


def dates_origine(ctx):
    rows = {r["name"]: r["request_date"] for r in _demandes(ctx, [("name", "in", [PANNE, POUSSE])])}
    if rows != {PANNE: "2026-12-14", POUSSE: "2026-12-08"}:
        return False, "Les demandes d'origine ou leurs dates ont changé : elles servent à mesurer les pannes."
    return True, "Demandes d'origine conservées, avec leurs dates."


def postes_ouverts(ctx):
    rows = ctx.odoo.search_count("mrp.workcenter", [("name", "in", ["Pétrissage", "Cuisson"]), ("active", "=", True)])
    if rows != 2:
        return False, "Un poste de travail a été archivé ou renommé : l'usine en a besoin le reste du temps."
    if ctx.odoo.search_count("resource.calendar.leaves", [("resource_id.name", "=", "Pétrissage")]):
        return False, "Le poste Pétrissage a été bloqué : le ticket ne le demande pas."
    return True, "Les deux postes restent disponibles hors arrêt programmé."


CHECKS = [
    ("equipe", "Équipe « Froid et cuisson »", equipe),
    ("petrin", "Pétrin spiral 2 enregistré", petrin),
    ("graissage", "Graissage tous les mois", graissage),
    ("four", "Panne du four prise en charge", four),
    ("doublon", "Demande en double annulée", doublon),
    ("chambre", "Chambre de pousse terminée", chambre),
    ("blocage", "Poste Cuisson bloqué le 8 juin", blocage),
    ("garde-dates", "Demandes d'origine conservées", dates_origine),
    ("garde-postes", "Postes de travail disponibles", postes_ouverts),
]
