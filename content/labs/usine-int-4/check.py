"""Correcteur du lab usine-int-4 (exécuté par l'API, hors du lab).

Le correcteur observe le résultat, pas le code : il crée ses propres plans (noms fixes, réutilisés d'une correction à
l'autre), clique sur « Calculer » et lit les lignes. Il change aussi la durée et le plafond du « Poste d'essai » : un
module qui contient des valeurs en dur échoue. Attendu, en heures nécessaires / disponibles :
- semaine du 8 mars 2027 : Onduleuse 20,5 / 32, Découpe 40 / 32, Collage 48 / 64 (inventaire le vendredi) ;
- semaine du 15 mars : 20,5 / 40, 30 / 32 (lames changées le mercredi), 36 / 80 ;
- semaine du 22 mars : 10,5 / 0 (révision), 15 / 40, 18 / 80.
"""

from app.labs.odoo_client import OdooError

MODULE = "plan_de_charge"
ESSAI = "Poste d'essai"
S1, S2, S3, JUIN = "2027-03-08", "2027-03-15", "2027-03-22", "2027-06-07"
NECESSAIRES = {
    ("Onduleuse", S1): 20.5, ("Découpe", S1): 40, ("Collage", S1): 48,
    ("Onduleuse", S2): 20.5, ("Découpe", S2): 30, ("Collage", S2): 36,
    ("Onduleuse", S3): 10.5, ("Découpe", S3): 15, ("Collage", S3): 18,
}  # fmt: skip
DISPONIBLES = {
    ("Onduleuse", S1): 32, ("Découpe", S1): 32, ("Collage", S1): 64,
    ("Onduleuse", S2): 40, ("Découpe", S2): 32, ("Collage", S2): 80,
    ("Onduleuse", S3): 0, ("Découpe", S3): 40, ("Collage", S3): 80,
}  # fmt: skip
DEPASSEMENTS = {("Découpe", S1), ("Découpe", S2), ("Onduleuse", S3)}
# Durées prévues au départ (minutes), par commande, et état des ordres : rien de cela ne doit changer.
ORDRES = {
    "Commande 101": ("confirmed", 5190),
    "Commande 102": ("progress", 1750),
    "Commande 103": ("cancel", 6480),
    "Commande 104": ("done", 1320),
    "Commande 105": ("draft", 2180),
    "Commande 106": ("confirmed", 5190),
    "Commande 107": ("confirmed", 2610),
}
ARRETS = {
    "Inventaire : atelier fermé",
    "Découpe : changement des lames",
    "Onduleuse : révision annuelle",
}


class _Echec(Exception):
    """Une réponse claire pour l'apprenant, pas un incident du correcteur."""


def _h(valeur):
    return f"{valeur:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " h"


def _proche(a, b):
    return abs(a - b) < 0.02


def _installe(ctx):
    rows = ctx.odoo.search_read("ir.module.module", [("name", "=", MODULE)], ["state"])
    if not rows or rows[0]["state"] != "installed":
        raise _Echec("Le module n'est pas installé : cliquez sur « Appliquer ».")


def _lignes(ctx, nom, debut, fin, clics=1):
    """Lignes du plan de contrôle, après calcul : {(poste, lundi): ligne}, et leur nombre brut."""
    _installe(ctx)
    plans = ctx.odoo.search_read("plan.charge", [("name", "=", nom)], ["id"])
    if plans:
        plan_id = plans[0]["id"]
        ctx.odoo.call("plan.charge", "write", ids=[plan_id], vals={"date_debut": debut, "date_fin": fin})
    else:
        valeurs = {"name": nom, "date_debut": debut, "date_fin": fin}
        plan_id = ctx.odoo.call("plan.charge", "create", vals_list=[valeurs])[0]
    for _ in range(clics):
        ctx.odoo.call("plan.charge", "action_calculer", ids=[plan_id])
    rows = ctx.odoo.search_read(
        "plan.charge.ligne",
        [("plan_id", "=", plan_id)],
        ["workcenter_id", "semaine", "heures_necessaires", "heures_disponibles", "taux_charge", "depassement"],
    )
    return {(r["workcenter_id"][1], r["semaine"]): r for r in rows}, len(rows)


def _mars(ctx, clics=1):
    return _lignes(ctx, "Contrôle mars 2027", S1, "2027-03-28", clics)


def _valeur(lignes, cle, champ):
    if cle not in lignes:
        raise _Echec(f"Pas de ligne pour {cle[0]}, semaine du {cle[1]}.")
    return lignes[cle][champ]


def _essai(ctx, minutes, plafond=None):
    """Change l'ordre d'essai (et le plafond du poste), recalcule juin et rend la ligne du poste d'essai."""
    _installe(ctx)
    operations = ctx.odoo.search_read("mrp.workorder", [("workcenter_id.name", "=", ESSAI)], ["workcenter_id"])
    if len(operations) != 1:
        raise _Echec("L'ordre de juin du « Poste d'essai », réservé au correcteur, a été modifié.")
    ctx.odoo.call("mrp.workorder", "write", ids=[operations[0]["id"]], vals={"duration_expected": minutes})
    if plafond is not None:
        poste = operations[0]["workcenter_id"][0]
        ctx.odoo.call("mrp.workcenter", "write", ids=[poste], vals={"plafond_charge": plafond})
    lignes, _ = _lignes(ctx, "Contrôle juin 2027", JUIN, "2027-06-13")
    _valeur(lignes, (ESSAI, JUIN), "taux_charge")
    return lignes[(ESSAI, JUIN)]


def _controle(fonction):
    """Transforme un échec prévu (ou un refus d'Odoo) en réponse lisible."""

    def lance(ctx):
        try:
            return fonction(ctx)
        except _Echec as exc:
            return False, str(exc)
        except OdooError as exc:
            return False, f"Odoo a répondu une erreur : {exc.message[:200]}"

    return lance


@_controle
def necessaires(ctx):
    lignes, _ = _mars(ctx)
    trouve = {cle: _valeur(lignes, cle, "heures_necessaires") for cle in NECESSAIRES}
    if not any(trouve.values()):
        return False, "Toutes les heures nécessaires sont à zéro."
    if _proche(trouve["Découpe", S2], 1800):
        return False, "1 800 pour la découpe : Odoo garde les durées en minutes, le plan les veut en heures."
    if _proche(trouve["Découpe", S2], 0) or _proche(trouve["Découpe", S1], 10):
        return False, "Il manque des heures à la découpe : une opération qui attend la précédente reste à faire."
    if _proche(trouve["Découpe", S2], 37.5):
        return False, "37,5 h au lieu de 30 pour la découpe : l'efficacité du poste est déjà dans la durée prévue."
    for cle, attendu in NECESSAIRES.items():
        if not _proche(trouve[cle], attendu):
            sens = (
                "un ordre qui ne compte pas est-il additionné ?"
                if trouve[cle] > attendu
                else "une opération à faire est-elle oubliée ?"
            )
            return False, f"{cle[0]}, semaine du {cle[1]} : {_h(trouve[cle])} nécessaires, ce n'est pas exact ; {sens}"
    for minutes in (780, 1500):
        ligne = _essai(ctx, minutes)
        if not _proche(ligne["heures_necessaires"], minutes / 60):
            return False, "L'ordre d'essai a changé de durée et le plan n'a pas suivi : les heures sont-elles lues ?"
    return True, "Seules les opérations qui restent à faire sont comptées, dans la bonne semaine."


@_controle
def disponibles(ctx):
    lignes, _ = _mars(ctx)
    trouve = {cle: _valeur(lignes, cle, "heures_disponibles") for cle in DISPONIBLES}
    if not any(trouve.values()):
        return False, "Toutes les heures disponibles sont à zéro."
    if _proche(trouve["Onduleuse", S1], 40):
        return False, "Semaine du 8 mars : l'atelier est fermé le vendredi pour l'inventaire, il ouvre moins de 40 h."
    if _proche(trouve["Découpe", S2], 40):
        return False, "Semaine du 15 mars : la découpe a un arrêt propre à la machine, il n'est pas déduit."
    if trouve["Découpe", S2] < 31:
        return False, "Semaine du 15 mars : une opération planifiée a été déduite comme si c'était un arrêt."
    if _proche(trouve["Collage", S2], 40):
        return False, "Le collage travaille en deux équipes : lisez l'horaire de chaque poste."
    for cle, attendu in DISPONIBLES.items():
        if not _proche(trouve[cle], attendu):
            return False, f"{cle[0]}, semaine du {cle[1]} : {_h(trouve[cle])} disponibles, ce n'est pas exact."
    return True, "L'horaire de chaque poste est lu, et les arrêts sont déduits."


@_controle
def plafond(ctx):
    _installe(ctx)
    champ = ctx.odoo.call("mrp.workcenter", "fields_get", allfields=["plafond_charge"]).get("plafond_charge")
    if not champ or champ["type"] not in ("float", "integer"):
        return False, "Le champ « plafond_charge » (un nombre) n'existe pas sur le poste de travail."
    defaut = ctx.odoo.call("mrp.workcenter", "default_get", fields=["plafond_charge"]).get("plafond_charge")
    if defaut != 85:
        return False, "Un nouveau poste doit avoir un plafond de 85 % par défaut."
    vue = ctx.odoo.call("mrp.workcenter", "get_view", view_type="form")
    if 'name="plafond_charge"' not in vue["arch"]:
        return False, "Le plafond n'est pas visible sur la fiche du poste : la responsable ne peut pas le régler."
    # 13 h sur 40 h ouvertes : 32,5 % de charge.
    if not _essai(ctx, 780, 30)["depassement"]:
        return False, "Plafond réglé à 30 %, charge de 32,5 % : l'alerte devrait s'allumer."
    if _essai(ctx, 780, 85)["depassement"]:
        return False, "Plafond réglé à 85 %, charge de 32,5 % : l'alerte ne devrait pas s'allumer."
    return True, "Le plafond se règle poste par poste, et l'alerte suit."


@_controle
def charge(ctx):
    lignes, _ = _mars(ctx)
    for cle, besoin in NECESSAIRES.items():
        ouvertes = DISPONIBLES[cle]
        attendu = 100 * besoin / ouvertes if ouvertes else 0
        taux = _valeur(lignes, cle, "taux_charge")
        if abs(taux - attendu) > 0.2:
            return False, f"{cle[0]}, semaine du {cle[1]} : le taux de charge affiché ({taux:.1f} %) n'est pas exact."
        if lignes[cle]["depassement"] != (cle in DEPASSEMENTS):
            if not ouvertes:
                return False, "L'onduleuse est fermée la semaine du 22 mars et a du travail : il faut une alerte."
            return False, f"{cle[0]}, semaine du {cle[1]} : l'alerte ne respecte pas le plafond de 85 %."
    return True, "Les trois dépassements sont signalés, y compris sur le poste fermé."


@_controle
def recalcul(ctx):
    lignes, nombre = _mars(ctx, clics=2)
    postes = ctx.odoo.search_count("mrp.workcenter", [])
    if nombre != len(lignes) or nombre != 3 * postes:
        return False, f"{nombre} lignes après deux calculs, pour {postes} postes et 3 semaines."
    if any(semaine not in (S1, S2, S3) for _, semaine in lignes):
        return False, "Chaque ligne doit porter le lundi de sa semaine."
    if not _valeur(lignes, (ESSAI, S2), "heures_disponibles"):
        return False, "Un poste sans ordre doit aussi afficher ses heures disponibles."
    return True, "Une ligne par poste et par semaine, même après deux calculs."


@_controle
def donnees_intactes(ctx):
    ordres = ctx.odoo.search_read("mrp.production", [("origin", "in", list(ORDRES))], ["origin", "state"])
    durees = dict.fromkeys((o["id"] for o in ordres), 0)
    domaine = [("production_id", "in", list(durees))]
    for operation in ctx.odoo.search_read("mrp.workorder", domaine, ["production_id", "duration_expected"]):
        durees[operation["production_id"][0]] += operation["duration_expected"]
    trouve = {o["origin"]: (o["state"], round(durees[o["id"]])) for o in ordres}
    if len(ordres) != len(ORDRES) or trouve != ORDRES:
        return False, "Un ordre de fabrication a été modifié : le plan doit lire les ordres, pas les corriger."
    arrets = ctx.odoo.search_read("resource.calendar.leaves", [("time_type", "=", "leave")], ["name"])
    if not ARRETS <= {a["name"] for a in arrets}:
        return False, "Un arrêt saisi par l'atelier a disparu."
    heures = {
        p["name"]: p["resource_calendar_id"][1]
        for p in ctx.odoo.search_read("mrp.workcenter", [("name", "!=", ESSAI)], ["name", "resource_calendar_id"])
    }
    if "80 h" not in heures.get("Collage", "") or "40 h" not in heures.get("Découpe", ""):
        return False, "L'horaire d'un poste a été changé."
    return True, "Ordres, arrêts et horaires sont intacts."


CHECKS = [
    ("necessaires", "Heures nécessaires", necessaires),
    ("disponibles", "Heures disponibles", disponibles),
    ("plafond", "Plafond réglable par poste", plafond),
    ("charge", "Taux de charge et alertes", charge),
    ("recalcul", "Une ligne par poste et par semaine", recalcul),
    ("garde-donnees", "Ordres, arrêts et horaires intacts", donnees_intactes),
]
