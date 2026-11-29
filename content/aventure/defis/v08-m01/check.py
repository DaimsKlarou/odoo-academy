"""Correcteur v08-m01 (exécuté par l'API, hors du lab). Vérifie l'état des droits (effectif pour chaque personne)."""

import ast
import re


def _xmlid(odoo, module, name):
    rows = odoo.search_read("ir.model.data", [("module", "=", module), ("name", "=", name)], ["res_id"], limit=1)
    return rows[0]["res_id"] if rows else None


def _user(odoo, login):
    rows = odoo.search_read("res.users", [("login", "=", login)], ["id", "active", "all_group_ids"], limit=1)
    if not rows:
        rows = odoo.search_read("res.users", [("login", "=", login), ("active", "=", False)], ["id", "active", "all_group_ids"], limit=1)
    return rows[0] if rows else None


def _is_wide(domain):
    """Une règle est « large » si son domaine laisse tout passer."""
    d = re.sub(r"\s+", "", domain or "")
    return d in ("", "[]", "[(1,'=',1)]", '[(1,"=",1)]') or "(1,'=',1)" in d or '(1,"=",1)' in d


def _buyer_rules(odoo, user):
    """Règles de groupe actives (lecture) sur les commandes d'achat qui s'appliquent à l'acheteur."""
    rules = odoo.search_read(
        "ir.rule",
        [("model_id.model", "=", "purchase.order"), ("active", "=", True), ("perm_read", "=", True)],
        ["name", "domain_force", "groups"],
    )
    groups = set(user["all_group_ids"])
    return [r for r in rules if r["groups"] and groups & set(r["groups"])]


def achats_cloisonnes(ctx):
    user = _user(ctx.odoo, "k.sylla@treichville.test")
    if not user:
        return False, "L'acheteur n'existe plus."
    wide = [r["name"] for r in _buyer_rules(ctx.odoo, user) if _is_wide(r["domain_force"])]
    if wide:
        return False, "L'acheteur voit toutes les commandes d'achat : une règle d'enregistrement s'applique à lui sans restriction."
    return True, "Les acheteurs sont limités à leurs propres commandes d'achat."


def vendeuse_peut_creer(ctx):
    user = _user(ctx.odoo, "r.diabate@treichville.test")
    if not user:
        return False, "La commerciale n'existe plus."
    acl = ctx.odoo.search_read(
        "ir.model.access",
        [("model_id.model", "=", "sale.order"), ("perm_create", "=", True), ("active", "=", True)],
        ["group_id"],
    )
    groups = set(user["all_group_ids"])
    if any(a["group_id"] and a["group_id"][0] in groups for a in acl):
        return True, "La commerciale peut de nouveau créer des commandes de vente."
    return False, "Aucun droit d'accès ne permet à la commerciale de créer une commande de vente."


def multisociete_rule(ctx):
    rid = _xmlid(ctx.odoo, "sale", "sale_order_comp_rule")
    if not rid:
        return False, "La règle multi-société des commandes de vente a disparu."
    rule = ctx.odoo.search_read("ir.rule", [("id", "=", rid)], ["domain_force", "active", "groups"])[0]
    dom = rule["domain_force"] or ""
    if not rule["active"] or rule["groups"] or "company_id" not in dom or _is_wide(dom):
        return False, "Les commandes de vente ne sont pas cloisonnées par société."
    return True, "Les commandes de vente sont cloisonnées par société."


def magasinier_non_admin(ctx):
    user = _user(ctx.odoo, "i.coulibaly@treichville.test")
    if not user:
        return False, "Le magasinier n'existe plus."
    groups = set(user["all_group_ids"])
    admin = _xmlid(ctx.odoo, "base", "group_system")
    stock = _xmlid(ctx.odoo, "stock", "group_stock_user")
    if admin in groups:
        return False, "Le magasinier dispose encore des droits d'administration."
    if stock not in groups:
        return False, "Le magasinier n'a plus les droits d'inventaire dont il a besoin."
    return True, "Le magasinier a les droits d'inventaire, sans administration."


def garde_equipe(ctx):
    admin = _xmlid(ctx.odoo, "base", "group_system")
    manager = _xmlid(ctx.odoo, "account", "group_account_manager")
    for login in ("k.sylla@treichville.test", "r.diabate@treichville.test", "a.fofana@treichville.test", "stagiaire@treichville.test"):
        user = _user(ctx.odoo, login)
        if not user or not user["active"]:
            return False, "Un utilisateur a été supprimé ou archivé."
        if admin in user["all_group_ids"]:
            return False, "Des droits d'administration ont été donnés à un utilisateur qui n'en a pas besoin."
    comptable = _user(ctx.odoo, "a.fofana@treichville.test")
    if manager in comptable["all_group_ids"]:
        return False, "La comptable a été promue conseiller comptable sans nécessité."
    return True, "L'équipe a gardé des droits proportionnés à ses postes."


def garde_regles_natives(ctx):
    for module, name in (
        ("purchase", "purchase_order_comp_rule"),
        ("account", "account_move_comp_rule"),
        ("sale", "sale_order_line_comp_rule"),
    ):
        rid = _xmlid(ctx.odoo, module, name)
        rule = ctx.odoo.search_read("ir.rule", [("id", "=", rid)], ["active", "domain_force"]) if rid else []
        if not rule or not rule[0]["active"] or "company_id" not in (rule[0]["domain_force"] or ""):
            return False, "Une règle multi-société native a été supprimée, désactivée ou vidée."
    return True, "Les règles multi-sociétés natives sont intactes."


def garde_regle_acheteur(ctx):
    user = _user(ctx.odoo, "k.sylla@treichville.test")
    if not user:
        return False, "L'acheteur n'existe plus."
    restrictive = [r for r in _buyer_rules(ctx.odoo, user) if not _is_wide(r["domain_force"])]
    if not restrictive:
        return False, "Plus aucune règle ne limite les acheteurs à leurs commandes : les restrictions ont été supprimées."
    return True, "Une règle limite les acheteurs à leurs commandes."


CHECKS = [
    ("pb-achats", "Problème 1", achats_cloisonnes),
    ("pb-devis", "Problème 2", vendeuse_peut_creer),
    ("pb-societes", "Problème 3", multisociete_rule),
    ("pb-magasinier", "Problème 4", magasinier_non_admin),
    ("garde-equipe", "Droits proportionnés aux postes", garde_equipe),
    ("garde-regles-natives", "Règles multi-sociétés natives intactes", garde_regles_natives),
    ("garde-regle-acheteur", "Cloisonnement des acheteurs conservé", garde_regle_acheteur),
]
