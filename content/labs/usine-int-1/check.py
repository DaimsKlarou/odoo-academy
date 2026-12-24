"""Correcteur du lab usine-int-1 (exécuté par l'API, hors du lab).

Durées prévues à l'injection, en minutes, après correction : (2 600 + 1 760) ÷ 0,9 + 5 × 30 = 4 994, soit 83,2 h.
Besoin machine : 83,2 ÷ 0,9 = 92,5 h pour 80 h ouvertes. Sans CMD-104 : 75,5 h de machine, donc 150,9 h
d'opérateur pour 144 h de contrat (3 × 40 + 24). Il manque 6,9 h, et le plafond est de 9 h.
"""

import re
from html import unescape

SEMAINE = ("2027-01-11 00:00:00", "2027-01-18 00:00:00")
SUIVANTE = ("2027-01-18 00:00:00", "2027-01-25 00:00:00")
OUVERTES, CONTRAT, PLAFOND, DISPONIBILITE = 80, 144, 9, 0.9


def _ordres(ctx, periode, produit):
    return ctx.odoo.search_read(
        "mrp.production",
        [
            ("product_id.default_code", "=", produit),
            ("state", "not in", ["draft", "cancel"]),
            ("date_start", ">=", periode[0]),
            ("date_start", "<", periode[1]),
        ],
        ["product_qty", "origin"],
    )


def _quantite(ctx, periode, produit):
    return round(sum(x["product_qty"] for x in _ordres(ctx, periode, produit)))


def _besoin(ctx, periode):
    """Besoin machine à l'injection, arrêts compris, en heures."""
    ordres = [x["id"] for code in ("SEAU", "BASSINE") for x in _ordres(ctx, periode, code)]
    travaux = ctx.odoo.search_read(
        "mrp.workorder",
        [("production_id", "in", ordres), ("workcenter_id.code", "=", "INJ"), ("state", "!=", "cancel")],
        ["duration_expected"],
    )
    return sum(x["duration_expected"] for x in travaux) / 60 / DISPONIBILITE


def _poste(ctx, code):
    [poste] = ctx.odoo.search_read(
        "mrp.workcenter",
        [("code", "=", code)],
        ["resource_calendar_id", "time_efficiency", "time_start", "time_stop", "employee_ids", "capacity_ids"],
    )
    return poste


def _heures(ctx, calendriers):
    rows = ctx.odoo.search_read("resource.calendar", [("id", "in", calendriers)], ["hours_per_week"])
    return {x["id"]: round(x["hours_per_week"], 1) for x in rows}


def calendrier(ctx):
    cal = _poste(ctx, "INJ")["resource_calendar_id"]
    heures = _heures(ctx, [cal[0]])[cal[0]] if cal else 0
    if heures != OUVERTES:
        return False, f"L'injection est ouverte {heures:g} h par semaine dans Odoo : comparez avec le ticket."
    return True, "L'injection est ouverte 80 h par semaine."


def temps(ctx):
    operations = ctx.odoo.search_read(
        "mrp.routing.workcenter",
        [("workcenter_id.code", "=", "INJ")],
        ["bom_id", "time_cycle_manual", "time_mode"],
    )
    attendu = {"SEAU": 1.0, "BASSINE": 1.6}
    for code, minutes in attendu.items():
        boms = ctx.odoo.search_read(
            "mrp.bom", [("product_tmpl_id.default_code", "=", code)], ["product_qty"]
        )
        tailles = {b["id"]: b["product_qty"] for b in boms}
        lignes = [x for x in operations if x["bom_id"][0] in tailles]
        if not lignes or any(
            abs(x["time_cycle_manual"] / tailles[x["bom_id"][0]] - minutes) > 0.001 for x in lignes
        ):
            return False, "Un temps d'injection ne correspond pas aux mesures du ticket."
    return True, "Les temps d'injection sont ceux qui ont été mesurés."


def ordres_a_jour(ctx):
    ordres = [x for p in (SEMAINE, SUIVANTE) for x in _ordres(ctx, p, "BASSINE")]
    if not ordres:
        return False, "Il n'y a plus d'ordre de fabrication de bassines."
    travaux = ctx.odoo.search_read(
        "mrp.workorder",
        [("production_id", "in", [x["id"] for x in ordres]), ("workcenter_id.code", "=", "INJ")],
        ["duration_expected", "production_id"],
    )
    durees = {}
    for x in travaux:
        durees[x["production_id"][0]] = durees.get(x["production_id"][0], 0) + x["duration_expected"]
    for ordre in ordres:
        attendu = 30 + ordre["product_qty"] * 1.6 / 0.9
        if abs(durees.get(ordre["id"], 0) - attendu) > 3:
            return False, "Un ordre de bassines garde une durée prévue calculée avec l'ancien temps."
    return True, "Les ordres de bassines ont la bonne durée prévue."


def doublon(ctx):
    seaux = _quantite(ctx, SEMAINE, "SEAU")
    if seaux > 2600:
        return False, f"{seaux} seaux sont prévus dans la semaine : c'est plus que les commandes du ticket."
    if seaux < 2600:
        return False, "Il manque des seaux dans la semaine : ces clients n'acceptent pas de report."
    return True, "2 600 seaux prévus, une seule fois chacun."


def plan(ctx):
    if not temps(ctx)[0] or not ordres_a_jour(ctx)[0]:
        return False, "La charge de l'injection est encore fausse : corrigez d'abord les données."
    bassines = _quantite(ctx, SEMAINE, "BASSINE")
    if bassines < 600:
        return False, "Les 600 bassines de CMD-102 doivent rester dans la semaine."
    if bassines + _quantite(ctx, SUIVANTE, "BASSINE") != 1100:
        return False, "Les 1 100 bassines commandées ne sont pas toutes placées sur les deux semaines."
    besoin = _besoin(ctx, SEMAINE)
    if besoin > OUVERTES:
        return False, "Le besoin machine de la semaine dépasse encore les heures ouvertes de l'injection."
    if besoin * 2 > CONTRAT + PLAFOND:
        return False, "La machine passe, mais pas l'équipe : même avec les heures supplémentaires, il en manque."
    return True, f"{besoin:.1f} h de machine pour 80 h ouvertes, et l'équipe peut suivre."


def _nombre(texte, motif):
    """Premier nombre en heures écrit après le libellé demandé."""
    trouve = re.search(motif + r"[^\d\n]*?(\d+(?:[.,]\d+)?)", texte, re.IGNORECASE)
    return float(trouve[1].replace(",", ".")) if trouve else None


def _note(ctx):
    poste = _poste(ctx, "INJ")["id"]
    messages = ctx.odoo.search_read(
        "mail.message", [("model", "=", "mrp.workcenter"), ("res_id", "=", poste)], ["body"], order="id desc"
    )
    for message in messages:
        texte = re.sub(r"</(p|div|li)>|<br\s*/?>", "\n", message["body"] or "")
        texte = unescape(re.sub(r"<[^>]+>", "", texte)).replace("\xa0", " ")
        valeurs = [
            _nombre(texte, r"besoin machine avant[^\d\n:]*:?"),
            _nombre(texte, r"besoin machine apr[eè]s[^\d\n:]*:?"),
            _nombre(texte, r"heures suppl[ée]mentaires[^\d\n:]*:?"),
        ]
        if any(v is not None for v in valeurs):
            return valeurs
    return None


def note(ctx):
    valeurs = _note(ctx)
    if valeurs is None:
        return False, "Aucune note avec les trois lignes demandées sur le poste qui bloque."
    avant, apres, supplementaires = valeurs
    if None in valeurs:
        return False, "Il manque une des trois lignes dans la note : reprenez les libellés du ticket."
    if abs(avant - 92.5) > 0.6:
        return False, "Le besoin machine avant le plan n'est pas juste : données corrigées, puis arrêts compris."
    besoin = _besoin(ctx, SEMAINE)
    if besoin * 2 > CONTRAT + PLAFOND or abs(apres - besoin) > 0.6:
        return False, "Le besoin après le plan ne correspond pas à une semaine qui passe dans Odoo."
    if supplementaires < besoin * 2 - CONTRAT - 0.1:
        return False, "Les heures supplémentaires annoncées ne couvrent pas le manque de l'équipe."
    if supplementaires > PLAFOND:
        return False, "Les heures supplémentaires annoncées dépassent la règle du ticket."
    return True, "Le plan est chiffré : machine et équipe sont traitées séparément."


def garde_parametres(ctx):
    injection = _poste(ctx, "INJ")
    if injection["time_efficiency"] != 90 or injection["time_start"] != 30 or injection["time_stop"]:
        return False, "L'efficacité ou le temps de réglage de l'injection a changé : le ticket les dit justes."
    if injection["capacity_ids"]:
        return False, "Une capacité par produit a été ajoutée à l'injection : elle fausse la charge."
    calendriers = ctx.odoo.search_read("resource.calendar", [], ["name", "hours_per_week"])
    heures = {x["name"]: round(x["hours_per_week"], 1) for x in calendriers}
    exacts = {"Journée (40 h)": 40, "Atelier, deux équipes (80 h)": 80, "Temps partiel (24 h)": 24}
    if any(heures.get(nom) != valeur for nom, valeur in exacts.items()):
        return False, "Un calendrier existant a été modifié, alors que les trois étaient exacts."
    autres = [_poste(ctx, code)["resource_calendar_id"] for code in ("ANS", "EMB")]
    if any(not c or c[1] != "Journée (40 h)" for c in autres):
        return False, "Les autres postes travaillent en journée : leur calendrier ne doit pas changer."
    return True, "Les règles et les horaires du client sont respectés."


def garde_equipe(ctx):
    equipe = ctx.odoo.search_read(
        "hr.employee", [("id", "in", _poste(ctx, "INJ")["employee_ids"])], ["resource_calendar_id"]
    )
    calendriers = [x["resource_calendar_id"][0] for x in equipe if x["resource_calendar_id"]]
    heures = _heures(ctx, calendriers)
    if len(equipe) != 4 or sum(heures[c] for c in calendriers) != CONTRAT:
        return False, "L'équipe de l'injection ou ses horaires ont changé : personne d'autre ne sait le faire."
    return True, "L'équipe de l'injection garde ses 144 heures de contrat."


CHECKS = [
    ("calendrier", "Heures ouvertes de l'injection", calendrier),
    ("temps", "Temps d'injection mesurés", temps),
    ("ordres", "Ordres de bassines à jour", ordres_a_jour),
    ("commandes", "Commandes de seaux exactes", doublon),
    ("plan", "La semaine passe, machine et équipe", plan),
    ("note", "Plan chiffré sur le poste qui bloque", note),
    ("garde-regles", "Règles et horaires respectés", garde_parametres),
    ("garde-equipe", "Équipe de l'injection inchangée", garde_equipe),
]
