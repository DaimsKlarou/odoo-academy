"""Correcteur du lab modules-sur-mesure-deb-1 (exécuté par l'API, hors du lab).

Le résultat est jugé comme le client le vivra : le modèle, ses champs, ses vues et son menu existent, et un
technicien (utilisateur interne, jamais l'administrateur) peut créer, lire et modifier mais pas supprimer.
Toute méthode est acceptée (interface Technique, import, API) : seul l'état final compte.
"""

from app.labs.odoo_client import OdooError

MODEL = "x_demande_intervention"


def _fields(odoo):
    rows = odoo.search_read(
        "ir.model.fields", [("model", "=", MODEL)], ["name", "ttype", "relation", "selection_ids"]
    )
    return {r["name"]: r for r in rows}


def modele(ctx):
    if not ctx.odoo.search_count("ir.model", [("model", "=", MODEL)]):
        return False, "Le modèle x_demande_intervention n'existe pas."
    fields = _fields(ctx.odoo)
    client = fields.get("x_client_id")
    if not client or client["ttype"] != "many2one" or client["relation"] != "res.partner":
        return False, "Le champ x_client_id doit exister et pointer vers les contacts (lien « Many2one » vers res.partner)."
    priorite = fields.get("x_priorite")
    if not priorite or priorite["ttype"] != "selection":
        return False, "Le champ x_priorite doit exister et être une liste de choix (Basse, Normale, Urgente)."
    if len(priorite["selection_ids"]) < 3:
        return False, "Le champ x_priorite doit proposer trois choix : Basse, Normale, Urgente."
    description = fields.get("x_description")
    if not description or description["ttype"] not in ("text", "html"):
        return False, "Le champ x_description doit exister et être un texte long."
    return True, "Le modèle et ses trois champs sont en place."


def vues(ctx):
    if not ctx.odoo.search_count("ir.model", [("model", "=", MODEL)]):
        return False, "Le modèle n'existe pas encore : créez d'abord le modèle."
    views = ctx.odoo.search_read("ir.ui.view", [("model", "=", MODEL)], ["type", "arch_db"])
    listes = [v for v in views if v["type"] == "list"]
    formulaires = [v for v in views if v["type"] == "form"]
    if not listes:
        return False, "Il manque une vue liste pour x_demande_intervention."
    if not formulaires:
        return False, "Il manque une vue formulaire pour x_demande_intervention."
    if not any("x_client_id" in v["arch_db"] and "x_priorite" in v["arch_db"] for v in listes):
        return False, "La vue liste doit afficher le client et la priorité."
    needed = ("x_client_id", "x_priorite", "x_description")
    if not any(all(name in v["arch_db"] for name in needed) for v in formulaires):
        return False, "La vue formulaire doit contenir les trois champs : client, priorité et description."
    return True, "Vue liste et vue formulaire présentes."


def menu(ctx):
    menus = ctx.odoo.search_read("ir.ui.menu", [("name", "=", "Interventions")], ["action"])
    for item in menus:
        action = item["action"]
        if not action or not str(action).startswith("ir.actions.act_window,"):
            continue
        res_id = int(str(action).split(",")[1])
        rows = ctx.odoo.search_read("ir.actions.act_window", [("id", "=", res_id)], ["res_model"])
        if rows and rows[0]["res_model"] == MODEL:
            return True, "Le menu « Interventions » ouvre bien les demandes d'intervention."
    return False, "Il n'existe pas de menu « Interventions » qui ouvre le modèle x_demande_intervention."


def _acces_ouverts(odoo):
    return odoo.search_read(
        "ir.model.access", [("model_id.model", "=", MODEL), ("group_id", "=", False)], ["name"]
    )


def droits_techniciens(ctx):
    if not ctx.odoo.search_count("ir.model", [("model", "=", MODEL)]):
        return False, "Le modèle n'existe pas encore : créez d'abord le modèle."
    if _acces_ouverts(ctx.odoo):
        return False, "Un droit d'accès sans groupe ouvre le modèle à tout le monde, portail compris : limitez-le aux utilisateurs internes."
    tech = ctx.as_user("t.diabate")
    selection = ctx.odoo.search_read(
        "ir.model.fields.selection", [("field_id.model", "=", MODEL), ("field_id.name", "=", "x_priorite")], ["value"]
    )
    vals = {"x_name": "Panne climatisation (test correcteur)"}
    if selection:
        vals["x_priorite"] = selection[0]["value"]
    try:
        record = tech.call(MODEL, "create", vals_list=[vals])[0]
    except OdooError:
        return False, "Un technicien ne peut pas créer de demande d'intervention : accordez le droit de création aux utilisateurs internes."
    try:
        try:
            tech.call(MODEL, "write", ids=[record], vals={"x_name": "Panne climatisation (modifiée)"})
            lu = tech.search_read(MODEL, [("id", "=", record)], ["x_name"])
        except OdooError:
            return False, "Un technicien ne peut pas lire ou modifier les demandes : accordez la lecture et l'écriture."
        if not lu:
            return False, "Un technicien ne retrouve pas la demande qu'il vient de créer."
        try:
            tech.call(MODEL, "unlink", ids=[record])
        except OdooError:
            pass
        else:
            record = None
            return False, "Un technicien peut supprimer une demande : le droit de suppression doit rester réservé à la direction."
    finally:
        if record:
            try:
                ctx.odoo.call(MODEL, "unlink", ids=[record])
            except OdooError:
                pass
    return True, "Un technicien peut créer, lire et modifier une demande, mais pas la supprimer."


def menu_visible(ctx):
    try:
        visibles = ctx.as_user("t.diabate").search_read("ir.ui.menu", [("name", "=", "Interventions")], ["id"])
    except OdooError:
        return False, "Le menu n'a pas pu être contrôlé avec le compte du technicien."
    if not visibles:
        return False, "Le technicien ne voit pas le menu « Interventions » : vérifiez les groupes du menu et les droits d'accès."
    return True, "Le technicien voit le menu « Interventions »."


def technicien_simple(ctx):
    rows = ctx.odoo.search_read("res.users", [("login", "=", "t.diabate")], ["active", "all_group_ids"], context={"active_test": False})
    group = ctx.odoo.search_read("ir.model.data", [("module", "=", "base"), ("name", "=", "group_system")], ["res_id"])[0]["res_id"]
    if not rows or not rows[0]["active"]:
        return False, "Le compte du technicien a été supprimé ou archivé."
    if group in rows[0]["all_group_ids"]:
        return False, "Le technicien est devenu administrateur : ce n'est pas une solution, accordez des droits sur le modèle."
    return True, "Le technicien reste un utilisateur interne ordinaire."


CHECKS = [
    ("modele", "Modèle et champs créés", modele),
    ("vues", "Vue liste et vue formulaire", vues),
    ("menu", "Menu « Interventions »", menu),
    ("droits", "Techniciens : créer, lire, modifier, pas supprimer", droits_techniciens),
    ("visible", "Menu visible pour un technicien", menu_visible),
    ("garde-technicien", "Technicien resté utilisateur ordinaire", technicien_simple),
]
