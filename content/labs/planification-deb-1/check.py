"""Correcteur du lab planification-deb-1 (exécuté par l'API, hors du lab).

Semaine du lundi 7 au dimanche 13 juin 2027. Les congés et les postes sont relus directement : le correcteur ne
dépend pas de l'avertissement de congé d'Odoo, qui ne s'affiche que pour les postes à venir.
"""

from datetime import datetime, timedelta

DEBUT, FIN = "2027-06-07 00:00:00", "2027-06-14 00:00:00"
AGENTS = {
    "Adama Bamba",
    "Brice Yao",
    "Fabrice Zadi",
    "Clarisse N'Dri",
    "Drissa Ouattara",
    "Hortense Aka",
    "Estelle Gnagne",
}
RONDE, PLATEAU, RIVIERA = "Ronde de nuit, entrepôt Vridi", "Accueil, siège Plateau", "Accueil, résidence Riviera"


def _date(texte):
    return datetime.strptime(texte, "%Y-%m-%d %H:%M:%S")


def _postes(ctx, debut=DEBUT, fin=FIN):
    rows = ctx.odoo.search_read(
        "planning.slot",
        [("start_datetime", ">=", debut), ("start_datetime", "<", fin)],
        ["name", "employee_id", "role_id", "start_datetime", "end_datetime", "state"],
        order="start_datetime, id",
    )
    for r in rows:
        r["agent"] = r["employee_id"][1] if r["employee_id"] else ""
        r["role"] = r["role_id"][1] if r["role_id"] else ""
        r["de"], r["a"] = _date(r["start_datetime"]), _date(r["end_datetime"])
        r["note"] = (r["name"] or "").strip()
    return rows


def _agents(ctx):
    rows = ctx.odoo.search_read(
        "hr.employee", [("name", "in", sorted(AGENTS))], ["name", "planning_role_ids", "resource_calendar_id"]
    )
    roles = {r["id"]: r["name"] for r in ctx.odoo.search_read("planning.role", [], ["name"])}
    for r in rows:
        r["roles"] = {roles.get(i, "") for i in r["planning_role_ids"]}
    return {r["name"]: r for r in rows}


def _conges(ctx):
    rows = ctx.odoo.search_read(
        "hr.leave",
        [("state", "=", "validate"), ("request_date_to", ">=", "2027-06-07"), ("request_date_from", "<", "2027-06-14")],
        ["employee_id", "request_date_from", "request_date_to"],
    )
    return [
        (
            r["employee_id"][1],
            _date(f"{r['request_date_from']} 00:00:00"),
            _date(f"{r['request_date_to']} 00:00:00") + timedelta(days=1),
        )
        for r in rows
    ]


def _en_conge(ctx, postes):
    """Premier poste qui touche un jour de congé de son agent, ou None."""
    conges = _conges(ctx)
    for p in postes:
        if any(p["agent"] == nom and p["de"] < fin and debut < p["a"] for nom, debut, fin in conges):
            return p
    return None


def role_video(ctx):
    roles = _agents(ctx).get("Estelle Gnagne", {}).get("roles", set())
    if ctx.odoo.search_count("planning.role", [("name", "=ilike", "Opérateur vidéo")]) == 0:
        return False, "Le rôle « Opérateur vidéo » n'existe pas dans Planification."
    if {r.lower() for r in roles} != {"opérateur vidéo"}:
        return False, "Le rôle existe, mais la fiche de Mme Estelle Gnagne ne le porte pas, ou en porte un autre."
    return True, "Rôle créé et donné à Mme Gnagne."


def modeles(ctx):
    rows = ctx.odoo.search_read(
        "planning.slot.template", [], ["start_time", "end_time", "duration_days", "role_id"]
    )
    trouves = {
        (r["start_time"], r["end_time"], r["duration_days"], r["role_id"][1] if r["role_id"] else "") for r in rows
    }
    if (7.0, 19.0, 1, "Portier") not in trouves:
        return False, "Il manque le modèle de jour : de 7 h à 19 h, pour le rôle Portier."
    if (19.0, 7.0, 2, "Rondier") not in trouves:
        return False, "Il manque le modèle de nuit : de 19 h à 7 h le lendemain, pour le rôle Rondier."
    return True, "Modèles de jour et de nuit prêts."


def horaire(ctx):
    agents = _agents(ctx)
    calendriers = {a["resource_calendar_id"][0] for a in agents.values() if a["resource_calendar_id"]}
    rows = ctx.odoo.search_read(
        "resource.calendar", [("id", "in", sorted(calendriers))], ["flexible_hours", "hours_per_day", "hours_per_week"]
    )
    bons = {
        r["id"]
        for r in rows
        if r["flexible_hours"] and round(r["hours_per_day"], 2) == 12 and round(r["hours_per_week"], 2) == 36
    }
    if not bons:
        return False, "Aucun agent n'a un horaire de travail flexible de 12 h par jour et 36 h par semaine."
    oublies = [n for n, a in agents.items() if (a["resource_calendar_id"] or [0])[0] not in bons]
    if oublies:
        return False, f"{len(oublies)} agent(s) gardent encore un autre horaire de travail."
    return True, "Les sept agents ont l'horaire de vacation."


def nuits(ctx):
    postes = [p for p in _postes(ctx) if p["note"] == RONDE]
    if len(postes) != 5:
        return False, f"La semaine compte {len(postes)} ronde(s) de nuit au lieu de 5."
    ouverts = sum(1 for p in postes if not p["agent"])
    if ouverts:
        return False, f"{ouverts} ronde(s) de nuit n'ont pas encore d'agent."
    agents = _agents(ctx)
    if any("Rondier" not in agents.get(p["agent"], {}).get("roles", set()) for p in postes):
        return False, "Une ronde est confiée à une personne qui n'a pas le rôle Rondier."
    genant = _en_conge(ctx, postes)
    if genant:
        return False, (
            f"La nuit du {genant['de']:%d/%m} touche un jour de congé de l'agent choisi. Pensez à l'heure de fin."
        )
    for avant, apres in zip(postes, postes[1:], strict=False):
        if avant["agent"] == apres["agent"]:
            return False, f"Le même agent fait deux nuits de suite à partir du {avant['de']:%d/%m}."
    return True, "Cinq nuits couvertes, sans congé touché ni nuits consécutives."


def double_affectation(ctx):
    postes = _postes(ctx)
    mardi = [p for p in postes if p["start_datetime"] == "2027-06-08 07:00:00" and p["note"] in (PLATEAU, RIVIERA)]
    if len(mardi) != 2:
        return False, "Le mardi 8 juin, les deux sites doivent garder chacun leur poste de 7 h à 19 h."
    if any(not p["agent"] for p in mardi):
        return False, "Le mardi 8 juin, un des deux sites n'a plus personne."
    agents = _agents(ctx)
    if any("Portier" not in agents.get(p["agent"], {}).get("roles", set()) for p in mardi):
        return False, "Le mardi 8 juin, un accueil est confié à une personne qui n'a pas le rôle Portier."
    for i, p in enumerate(postes):
        for q in postes[i + 1 :]:
            if p["agent"] and p["agent"] == q["agent"] and p["de"] < q["a"] and q["de"] < p["a"]:
                return False, f"{p['agent']} est à deux endroits à la fois le {q['de']:%d/%m}."
    if _en_conge(ctx, mardi):
        return False, "Le mardi 8 juin, un des deux sites compte sur une personne en congé."
    return True, "Une personne différente et présente sur chaque site."


def video(ctx):
    postes = [p for p in _postes(ctx) if p["agent"] == "Estelle Gnagne"]
    if not postes:
        return False, "Aucun poste n'est prévu pour Mme Estelle Gnagne cette semaine-là."
    bons = [
        p
        for p in postes
        if (p["start_datetime"], p["end_datetime"]) == ("2027-06-12 07:00:00", "2027-06-12 19:00:00")
    ]
    if not bons:
        return False, "Le poste de Mme Gnagne n'est pas le samedi 12 juin de 7 h à 19 h."
    if bons[0]["role"].lower() != "opérateur vidéo":
        return False, "Le poste de Mme Gnagne n'indique pas le bon rôle."
    return True, "Poste de surveillance vidéo créé le samedi 12 juin."


def publication(ctx):
    postes = _postes(ctx)
    brouillons = [p for p in postes if p["state"] != "published"]
    if brouillons:
        return False, f"{len(brouillons)} poste(s) de la semaine du 7 juin sont encore invisibles pour les agents."
    return True, "Semaine du 7 juin publiée."


def semaine_suivante(ctx):
    rows = _postes(ctx, "2027-06-14 00:00:00", "2027-06-21 00:00:00")
    if [(p["agent"], p["start_datetime"]) for p in rows] != [
        ("Hortense Aka", "2027-06-14 07:00:00"),
        ("Hortense Aka", "2027-06-16 07:00:00"),
    ]:
        return False, "Les postes de la semaine du 14 juin ont changé : le ticket ne le demande pas."
    if any(p["state"] != "draft" for p in rows):
        return False, "La semaine du 14 juin a été publiée alors qu'elle n'est pas prête."
    return True, "Semaine du 14 juin laissée en brouillon."


def conges_intacts(ctx):
    attendus = {
        ("Brice Yao", "07-07"),
        ("Drissa Ouattara", "08-08"),
        ("Fabrice Zadi", "10-11"),
    }
    trouves = {(nom, f"{debut:%d}-{fin - timedelta(days=1):%d}") for nom, debut, fin in _conges(ctx)}
    if not attendus <= trouves:
        return False, "Un congé accordé a été modifié ou annulé : c'est le planning qui s'adapte aux congés."
    return True, "Congés accordés respectés."


def accueils(ctx):
    postes = [p for p in _postes(ctx) if p["note"] == PLATEAU and p["agent"]]
    jours = {p["de"].day for p in postes if p["de"].hour == 7}
    if not {7, 9, 10, 11} <= jours:
        return False, "Un accueil du siège Plateau, déjà prévu, a disparu ou n'a plus d'agent."
    return True, "Accueils du Plateau conservés."


CHECKS = [
    ("role", "Rôle « Opérateur vidéo »", role_video),
    ("modeles", "Modèles de postes de jour et de nuit", modeles),
    ("horaire", "Horaire de travail par vacations", horaire),
    ("nuits", "Cinq rondes de nuit couvertes", nuits),
    ("double", "Double affectation du 8 juin résolue", double_affectation),
    ("video", "Poste vidéo du samedi", video),
    ("publication", "Semaine publiée", publication),
    ("garde-semaine", "Semaine suivante en brouillon", semaine_suivante),
    ("garde-conges", "Congés accordés respectés", conges_intacts),
    ("garde-accueils", "Accueils du Plateau conservés", accueils),
]
