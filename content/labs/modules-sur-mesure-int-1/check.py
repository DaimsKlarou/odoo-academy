"""Correcteur du lab modules-sur-mesure-int-1 (exécuté par l'API, hors du lab).

Le correcteur observe le comportement réel du module : il crée des visites avec les droits de deux commerciaux
(ctx.as_user), vérifie ce que chacun voit, tente une suppression, et lit la vue de la fiche contact. Les visites de
contrôle ont un nom fixe : elles sont réutilisées d'une correction à l'autre au lieu de s'accumuler.
« garde-contacts » vérifie que la fiche contact s'ouvre encore (il doit réussir avant comme après).
"""

from datetime import UTC, datetime

from app.labs.odoo_client import OdooError

MODULE = "academy_visites"
MODEL = "academy.visite"
CLIENT = "Cabinet Bamba & Associés"
VISITE_AWA = "Visite de contrôle (Awa)"
VISITE_KOFFI = "Visite de contrôle (Koffi)"
ABSENT = "Le module n'est pas installé : cliquez sur « Appliquer »."
CHAMPS = [  # (nom, types acceptés, obligatoire, modèle lié)
    ("name", {"char"}, True, None),
    ("partner_id", {"many2one"}, True, "res.partner"),
    ("date", {"date"}, False, None),
    ("user_id", {"many2one"}, False, "res.users"),
    ("note", {"text", "html", "char"}, False, None),
]


class _Echec(Exception):
    """Une réponse claire pour l'apprenant, pas un incident du correcteur."""


def _erreur(exc):
    if exc.status == 404:
        return ABSENT
    return f"Odoo a répondu une erreur : {exc.message}"


def _id_utilisateur(ctx, login):
    return ctx.odoo.search_read("res.users", [("login", "=", login)], ["id"])[0]["id"]


def _client_id(ctx):
    return ctx.odoo.search_read("res.partner", [("name", "=", CLIENT)], ["id"])[0]["id"]


def _visite_de(ctx, login, nom):
    """Visite de contrôle d'un commercial (créée avec SES droits si elle n'existe pas encore)."""
    client = ctx.as_user(login)
    try:
        trouvees = client.search_read(MODEL, [("name", "=", nom)], ["id"])
        if trouvees:
            return trouvees[0]["id"]
        return client.call(MODEL, "create", vals_list=[{"name": nom, "partner_id": _client_id(ctx)}])[0]
    except OdooError as exc:
        raise _Echec(
            ABSENT if exc.status == 404 else f"{login} ne peut pas créer ou lire une visite : {exc.message}"
        ) from exc


def installe(ctx):
    rows = ctx.odoo.search_read("ir.module.module", [("name", "=", MODULE)], ["state"])
    if not rows or rows[0]["state"] != "installed":
        return False, "Le module academy_visites n'est pas installé : cliquez sur « Appliquer »."
    return True, "Le module academy_visites est installé."


def modele(ctx):
    rows = ctx.odoo.search_read(
        "ir.model.fields", [("model", "=", MODEL)], ["name", "ttype", "required", "relation"]
    )
    par_nom = {r["name"]: r for r in rows}
    if "name" not in par_nom:
        return False, "Le modèle academy.visite n'existe pas encore (ou n'a aucun champ) : écrivez-le puis « Appliquer »."
    for nom, types, obligatoire, relation in CHAMPS:
        champ = par_nom.get(nom)
        if champ is None:
            return False, f"Le champ « {nom} » manque."
        if champ["ttype"] not in types:
            return False, f"Le champ « {nom} » est de type {champ['ttype']} (attendu : {' ou '.join(sorted(types))})."
        if obligatoire and not champ["required"]:
            return False, f"Le champ « {nom} » doit être obligatoire."
        if relation and champ["relation"] != relation:
            return False, f"Le champ « {nom} » doit pointer vers {relation} (il pointe vers {champ['relation']})."
    return True, "Le modèle a ses cinq champs, avec les bons types et les champs obligatoires."


def defauts(ctx):
    try:
        awa = ctx.as_user("awa.diarra")
        valeurs = awa.call(MODEL, "default_get", fields=["date", "user_id"])
    except OdooError as exc:
        return False, _erreur(exc)
    if valeurs.get("user_id") != _id_utilisateur(ctx, "awa.diarra"):
        return False, "Le commercial doit être, par défaut, l'utilisateur connecté."
    jour = valeurs.get("date")
    if not jour:
        return False, "La date doit être celle du jour par défaut."
    ecart = abs((datetime.now(UTC).date() - datetime.fromisoformat(str(jour)).date()).days)
    if ecart > 1:
        return False, f"La date par défaut ({jour}) doit être celle d'aujourd'hui."
    return True, "La date du jour et le commercial connecté sont proposés par défaut."


def droits(ctx):
    lignes = ctx.odoo.search_read(
        "ir.model.access",
        [("model_id.model", "=", MODEL)],
        ["group_id", "perm_read", "perm_write", "perm_create", "perm_unlink"],
    )
    if not lignes:
        return False, "Aucun droit d'accès n'est déclaré (security/ir.model.access.csv) : personne ne peut utiliser le modèle."
    if any(not ligne["group_id"] for ligne in lignes):
        return False, "Un droit est donné à tout le monde, portail compris : il doit viser le groupe des utilisateurs internes."
    try:
        visite = _visite_de(ctx, "awa.diarra", VISITE_AWA)
        awa = ctx.as_user("awa.diarra")
        awa.call(MODEL, "write", ids=[visite], vals={"note": "Mise à jour de contrôle"})
    except _Echec as exc:
        return False, str(exc)
    except OdooError as exc:
        return False, f"Un utilisateur interne doit pouvoir modifier une visite : {exc.message}"
    try:
        awa.call(MODEL, "unlink", ids=[visite])
    except OdooError:
        return True, "Les utilisateurs internes consultent, créent et modifient, sans pouvoir supprimer."
    return False, "Un utilisateur interne a pu supprimer une visite : le droit de suppression doit être refusé."


def regle(ctx):
    try:
        visite_awa = _visite_de(ctx, "awa.diarra", VISITE_AWA)
        visite_koffi = _visite_de(ctx, "koffi.nguessan", VISITE_KOFFI)
    except _Echec as exc:
        return False, str(exc)
    voit = {}
    for login in ("awa.diarra", "koffi.nguessan"):
        voit[login] = {r["id"] for r in ctx.as_user(login).search_read(MODEL, [], ["id"])}
    if visite_koffi in voit["awa.diarra"]:
        return False, "Awa voit la visite de Koffi : la règle d'enregistrement manque ou son domaine est faux."
    if visite_awa in voit["koffi.nguessan"]:
        return False, "Koffi voit la visite d'Awa : la règle d'enregistrement ne limite pas à ses visites."
    if visite_awa not in voit["awa.diarra"] or visite_koffi not in voit["koffi.nguessan"]:
        return False, "Un commercial ne voit plus ses propres visites : le domaine de la règle est trop strict."
    try:
        ctx.as_user("koffi.nguessan").call(MODEL, "read", ids=[visite_awa], fields=["name"])
        return False, "Koffi peut lire la visite d'Awa par son identifiant : la règle doit aussi protéger la lecture directe."
    except OdooError:
        pass
    vues_par_admin = {r["id"] for r in ctx.odoo.search_read(MODEL, [("id", "in", [visite_awa, visite_koffi])], ["id"])}
    if vues_par_admin != {visite_awa, visite_koffi}:
        return False, "Les administrateurs doivent voir toutes les visites : ajoutez une règle pour leur groupe."
    return True, "Chaque commercial ne voit que ses visites, et les administrateurs voient tout."


def onglet(ctx):
    vues = ctx.odoo.call("res.partner", "get_views", views=[[False, "form"]])
    arche = vues["views"]["form"]["arch"]
    if "visite_ids" not in arche:
        return False, "La fiche contact n'affiche pas encore les visites (vue héritée de res.partner)."
    return True, "La fiche contact affiche l'onglet des visites."


def garde_contacts(ctx):
    try:
        vues = ctx.odoo.call("res.partner", "get_views", views=[[False, "form"]])
    except OdooError as exc:
        return False, f"La fiche contact ne s'ouvre plus : {exc.message}"
    ok = bool(vues["views"]["form"]["arch"]) and ctx.odoo.search_count("res.partner", []) > 0
    return ok, "La fiche contact s'ouvre." if ok else "La fiche contact est cassée."


CHECKS = [
    ("installe", "Le module est installé dans Odoo", installe),
    ("modele", "Modèle academy.visite et ses champs", modele),
    ("defauts", "Date du jour et commercial par défaut", defauts),
    ("droits", "Droits d'accès sans suppression", droits),
    ("regle", "Chaque commercial voit ses visites", regle),
    ("onglet", "Onglet « Visites » sur la fiche contact", onglet),
    ("garde-contacts", "La fiche contact s'ouvre toujours", garde_contacts),
]
