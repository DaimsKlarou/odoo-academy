"""Correcteur du lab gestion-projet-deb-1 (exécuté par l'API, hors du lab).

Le classement attendu suit le cours : « Fit » = couvert par le standard ou le paramétrage ; « Gap » = développement ou
connecteur externe, avec une priorité tirée de ce qui a été dit en atelier (voir la description de chaque besoin).
Les messages disent combien de besoins sont mal classés, jamais lesquels : c'est à l'apprenant de relire l'atelier.
"""

import datetime

ALL = {"active_test": False}
FIT, GAP = "Fit", "Gap"
INDISPENSABLE, SOUHAITABLE, PLUS_TARD = "Indispensable au démarrage", "Souhaitable", "Plus tard"
PRIORITES = {INDISPENSABLE, SOUHAITABLE, PLUS_TARD}

BESOINS = {
    "Devis, confirmation et facturation": (FIT, None),
    "TVA à 18 % et prix grossiste": (FIT, None),
    "Commission des commerciaux": (GAP, INDISPENSABLE),
    "Suivi GPS des livreurs": (GAP, PLUS_TARD),
    "Congés des employés": (FIT, None),
    "Factures à notre image": (FIT, None),
    "Prix d'achat réservés": (FIT, None),
    "SMS aux clients": (GAP, SOUHAITABLE),
}
PROJET = "Déploiement Odoo — Les Délices de Marcory"


def _tasks(odoo):
    """Les tâches « besoin » avec les noms de leurs étiquettes."""
    tags = {t["id"]: t["name"] for t in odoo.search_read("project.tags", [], ["name"])}
    rows = odoo.search_read(
        "project.task",
        [("project_id.name", "=", PROJET), ("name", "in", list(BESOINS))],
        ["name", "tag_ids"],
        context=ALL,
    )
    return {r["name"]: {tags.get(i) for i in r["tag_ids"]} for r in rows}


def classement(ctx):
    tasks = _tasks(ctx.odoo)
    faux = 0
    for name, (attendu, _) in BESOINS.items():
        marques = tasks.get(name, set()) & {FIT, GAP}
        if marques != {attendu}:
            faux += 1
    if faux:
        return False, f"{faux} besoin(s) sur {len(BESOINS)} ne portent pas la bonne étiquette (ou aucune, ou les deux) : Fit = standard ou paramétrage, Gap = développement ou connecteur."
    return True, "Les 8 besoins sont correctement qualifiés Fit ou Gap."


def priorites(ctx):
    tasks = _tasks(ctx.odoo)
    faux = 0
    for name, (statut, priorite) in BESOINS.items():
        if statut != GAP:
            continue
        marques = tasks.get(name, set()) & PRIORITES
        if marques != {priorite}:
            faux += 1
    if faux:
        return False, f"{faux} Gap(s) sur 3 n'ont pas la bonne priorité : relisez ce qui a été dit en atelier sur l'urgence de chacun (une seule priorité par Gap)."
    return True, "Chaque Gap a la priorité qui découle de l'atelier."


def recette(ctx):
    odoo = ctx.odoo
    project = odoo.search_read("project.project", [("name", "=", PROJET)], ["id", "date_start", "date"], context=ALL)
    if not project or not project[0]["date"]:
        return False, "Vérification impossible : le projet ou sa date de mise en production a disparu."
    tasks = odoo.search_read(
        "project.task",
        [("project_id", "=", project[0]["id"]), ("name", "ilike", "recette")],
        ["name", "user_ids", "date_deadline"],
    )
    if not tasks:
        return False, "Il n'y a pas de tâche « Recette utilisateurs » dans le projet."
    task = next((t for t in tasks if t["user_ids"] and t["date_deadline"]), tasks[0])
    if not task["user_ids"]:
        return False, "La tâche de recette n'a pas de responsable."
    if not task["date_deadline"]:
        return False, "La tâche de recette n'a pas d'échéance."
    echeance = datetime.date.fromisoformat(str(task["date_deadline"])[:10])
    fin = datetime.date.fromisoformat(str(project[0]["date"])[:10])
    debut = datetime.date.fromisoformat(str(project[0]["date_start"])[:10])
    if echeance > fin - datetime.timedelta(days=14):
        return False, "La recette finit trop tard : il faut au moins 2 semaines avant la mise en production (date de fin du projet)."
    if echeance < debut:
        return False, "L'échéance de la recette précède le début du projet."
    return True, "La recette a un responsable et finit au moins 2 semaines avant la mise en production."


def besoins_intacts(ctx):
    tasks = _tasks(ctx.odoo)
    manquants = [name for name in BESOINS if name not in tasks]
    if manquants:
        return False, f"{len(manquants)} besoin(s) ont été supprimés, archivés ou renommés : ne touchez pas aux besoins du client."
    return True, "Les 8 besoins du client sont intacts."


CHECKS = [
    ("classement", "Besoins qualifiés Fit / Gap", classement),
    ("priorites", "Priorité de chaque Gap", priorites),
    ("recette", "Recette planifiée avant la mise en production", recette),
    ("garde-besoins", "Besoins du client intacts", besoins_intacts),
]
