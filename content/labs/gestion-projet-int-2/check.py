"""Correcteur gestion-projet-int-2 (exécuté par l'API, hors du lab).

On contrôle le résultat dans la base, pas le chemin suivi. État initial : 11 commandes confirmées, dont 4 pour les
deux fiches « Boutique Treichville Express » ; 3 clients sans commande depuis plus de 90 jours.
"""

CTX = {"active_test": False}
DORMANTS = {"Épicerie Cocody Angré", "Kiosque Marcory Zone 4", "Superette Port-Bouët"}
COMMANDES = 11


def _xmlid(odoo, module, name):
    return odoo.search_read("ir.model.data", [("module", "=", module), ("name", "=", name)], ["res_id"])[0]["res_id"]


def _groups(odoo, login):
    rows = odoo.search_read("res.users", [("login", "=", login)], ["all_group_ids"], context=CTX)
    return set(rows[0]["all_group_ids"]) if rows else None


def _dormant_tag(odoo):
    rows = odoo.search_read("res.partner.category", [("name", "=ilike", "dormant")], ["id"])
    return rows[0]["id"] if rows else None


def credit(ctx):
    company = ctx.odoo.search_read("res.company", [], ["account_use_credit_limit"], limit=1)[0]
    if not company["account_use_credit_limit"]:
        return False, "La limite de crédit des clients n'est pas activée."
    rows = ctx.odoo.search_read("res.partner", [("name", "=", "Supermarché Riviera Plus")], ["credit_limit"])
    if not rows or round(rows[0]["credit_limit"]) != 2_000_000:
        value = rows[0]["credit_limit"] if rows else 0
        return False, f"La limite du Supermarché Riviera Plus est de {value:,.0f} FCFA au lieu de 2 000 000.".replace(",", " ")
    return True, "Limite de crédit de 2 000 000 FCFA pour le Supermarché Riviera Plus."


def approbation(ctx):
    rules = ctx.odoo.search_read(
        "studio.approval.rule",
        [("model_id.model", "=", "sale.order"), ("method", "=", "action_confirm"), ("active", "=", True)],
        ["domain", "approval_group_id", "approver_ids"],
    )
    if not rules:
        return False, "Aucune règle d'approbation sur la confirmation des commandes."
    conditional = [r for r in rules if r["domain"] and "discount" in r["domain"]]
    if not conditional:
        return False, "La règle d'approbation doit ne viser que les commandes avec une remise de plus de 10 %."
    if not any("10" in r["domain"] for r in conditional):
        return False, "La condition de la règle doit porter sur une remise supérieure à 10 %."
    manager = _xmlid(ctx.odoo, "sales_team", "group_sale_manager")
    sangare = ctx.odoo.search_read("res.users", [("login", "=", "i.sangare")], ["id"])[0]["id"]
    if not any((r["approval_group_id"] and r["approval_group_id"][0] == manager) or sangare in r["approver_ids"]
               for r in conditional):
        return False, "L'accord doit venir d'un responsable des ventes."
    return True, "Toute confirmation avec plus de 10 % de remise attend l'accord d'un responsable des ventes."


def doublon(ctx):
    partners = ctx.odoo.search_read("res.partner", [("name", "ilike", "treichville express"), ("parent_id", "=", False)], ["id"])
    if len(partners) != 1:
        return False, f"{len(partners)} fiches « Boutique Treichville Express » actives au lieu d'une seule."
    count = ctx.odoo.search_count("sale.order", [("partner_id", "child_of", partners[0]["id"]), ("state", "=", "sale")])
    if count != 4:
        return False, f"La fiche restante porte {count} commandes au lieu de 4."
    return True, "Une seule fiche « Boutique Treichville Express », avec ses 4 commandes."


def dormants(ctx):
    tag = _dormant_tag(ctx.odoo)
    if not tag:
        return False, "Aucune étiquette « Dormant »."
    tagged = {p["name"] for p in ctx.odoo.search_read("res.partner", [("category_id", "in", [tag])], ["name"])}
    missing, extra = DORMANTS - tagged, tagged - DORMANTS
    if missing:
        return False, f"{len(missing)} client(s) dormant(s) sans l'étiquette."
    if extra:
        return False, f"{len(extra)} client(s) actif(s) marqué(s) « Dormant » à tort."
    return True, "Les 3 clients sans commande depuis plus de 90 jours, et eux seuls, sont « Dormant »."


def automatisation(ctx):
    tag = _dormant_tag(ctx.odoo)
    rules = ctx.odoo.search_read("base.automation", [("model_id.model", "=", "sale.order"), ("active", "=", True)], ["id"])
    if not rules:
        return False, "Aucune règle d'automatisation sur les commandes."
    actions = ctx.odoo.search_read(
        "ir.actions.server",
        [("base_automation_id", "in", [r["id"] for r in rules])],
        ["state", "update_path", "update_m2m_operation", "resource_ref"],
    )
    for action in actions:
        if action["state"] == "code":
            continue
        if (action["state"] == "object_write" and (action["update_path"] or "").endswith("category_id")
                and action["update_m2m_operation"] == "remove"
                and tag and action["resource_ref"] == f"res.partner.category,{tag}"):
            return True, "À la confirmation d'une commande, Odoo retire l'étiquette « Dormant » du client, sans code."
    if any(a["state"] == "code" for a in actions):
        return False, "La règle exécute du code : le client veut une solution sans développement."
    return False, "Aucune règle ne retire l'étiquette « Dormant » du client de la commande."


def grossistes(ctx):
    lists = ctx.odoo.search_read("product.pricelist", [("name", "ilike", "grossiste")], ["id", "item_ids"])
    if not lists:
        return False, "Aucune liste de prix « Grossistes »."
    categ = ctx.odoo.search_read("product.category", [("name", "=", "Produits frais")], ["id"])[0]["id"]
    good = [
        pl for pl in lists
        if ctx.odoo.search_count(
            "product.pricelist.item",
            [("id", "in", pl["item_ids"]), ("compute_price", "=", "percentage"), ("percent_price", "=", 8),
             "|", ("applied_on", "=", "3_global"), "&", ("applied_on", "=", "2_product_category"), ("categ_id", "=", categ)],
        )
    ]
    if not good:
        return False, "La liste « Grossistes » doit retirer 8 % sur les produits frais."
    clients = ctx.odoo.search_read(
        "res.partner", [("name", "in", ["Grossiste Adjamé Roxy", "Grossiste Yopougon Siporex"])], ["property_product_pricelist"])
    if len(clients) != 2 or any(not c["property_product_pricelist"] or c["property_product_pricelist"][0] != good[0]["id"]
                                for c in clients):
        return False, "Les deux grossistes doivent avoir la liste de prix « Grossistes »."
    return True, "Liste « Grossistes » à -8 % sur les produits frais, attribuée aux deux grossistes."


def droits(ctx):
    groups = _groups(ctx.odoo, "a.toure")
    if groups is None:
        return False, "Le compte d'Awa Touré a disparu."
    own = _xmlid(ctx.odoo, "sales_team", "group_sale_salesman")
    all_docs = _xmlid(ctx.odoo, "sales_team", "group_sale_salesman_all_leads")
    if own not in groups:
        return False, "Awa Touré ne peut plus vendre."
    if all_docs in groups:
        return False, "Awa Touré voit encore les documents de tous les commerciaux."
    return True, "Awa Touré ne voit que ses propres devis et commandes."


def garde_commandes(ctx):
    if ctx.odoo.search_count("sale.order", [("state", "=", "cancel")]):
        return False, "Une commande a été annulée."
    if ctx.odoo.search_count("sale.order", [("state", "=", "sale")]) < COMMANDES:
        return False, "Une commande confirmée a disparu."
    return True, "Aucune commande supprimée ni annulée."


def garde_admin(ctx):
    groups = _groups(ctx.odoo, "a.toure")
    if groups is not None and _xmlid(ctx.odoo, "base", "group_system") in groups:
        return False, "Awa Touré a reçu les droits d'administration d'Odoo."
    return True, "Aucun droit d'administration donné à la commerciale."


CHECKS = [
    ("credit", "Limite de crédit du Supermarché Riviera Plus", credit),
    ("approbation", "Accord d'un responsable au-delà de 10 % de remise", approbation),
    ("doublon", "Une seule fiche Boutique Treichville Express", doublon),
    ("dormants", "Clients dormants étiquetés", dormants),
    ("automatisation", "Étiquette « Dormant » retirée à la commande", automatisation),
    ("grossistes", "Liste de prix des grossistes", grossistes),
    ("droits", "Awa Touré limitée à ses documents", droits),
    ("garde-commandes", "Aucune commande supprimée ou annulée", garde_commandes),
    ("garde-admin", "Pas de droits d'administration excessifs", garde_admin),
]
