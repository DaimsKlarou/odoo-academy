"""Correcteur v10-m01 (exécuté par l'API, hors du lab)."""

import datetime

NOGC = {"context": {"active_test": False}}


def _one(odoo, model, domain, fields):
    rows = odoo.search_read(model, domain, fields, limit=1, **NOGC)
    return rows[0] if rows else None


def stock_suivi(ctx):
    p = _one(ctx.odoo, "product.product", [("default_code", "=", "BRI-15")], ["is_storable", "active"])
    if not p or not p["active"]:
        return False, "La fiche des briques a disparu."
    if not p["is_storable"]:
        return False, "Le stock des briques n'est pas suivi : les quantités ne bougent pas."
    return True, "Le stock des briques est suivi."


def carrelage_tva(ctx):
    p = _one(ctx.odoo, "product.product", [("default_code", "=", "CAR-60")], ["taxes_id"])
    if not p:
        return False, "La fiche du carrelage a disparu."
    taxes = ctx.odoo.search_read("account.tax", [("id", "in", p["taxes_id"]), ("type_tax_use", "=", "sale")], ["amount"])
    if not any(abs(t["amount"] - 18) < 0.001 for t in taxes):
        return False, "Le carrelage est vendu sans la TVA de 18 %."
    return True, "Le carrelage est vendu avec la TVA de 18 %."


def prix_fournisseur(ctx):
    infos = ctx.odoo.search_read(
        "product.supplierinfo",
        [("partner_id.name", "=", "Cimenterie de Vridi"), ("product_tmpl_id.name", "ilike", "CPJ 45")],
        ["price"],
        **NOGC,
    )
    if not infos:
        return False, "Il n'y a plus de prix fournisseur pour le ciment."
    if any(not (4320 <= i["price"] <= 5280) for i in infos):
        return False, "Le prix d'achat du ciment chez la cimenterie n'est pas cohérent avec ses derniers prix (4 800 F)."
    return True, "Le prix d'achat du ciment est cohérent avec les derniers bons de commande."


def paiement_lettre(ctx):
    inv = _one(ctx.odoo, "account.move", [("partner_id.name", "=", "Quincaillerie Adjamé"), ("move_type", "=", "out_invoice")], ["payment_state", "state"])
    if not inv:
        return False, "La facture du client d'Adjamé a disparu."
    if inv["payment_state"] not in ("paid", "in_payment"):
        return False, "La facture du client d'Adjamé apparaît toujours impayée alors que son virement est enregistré."
    return True, "La facture du client d'Adjamé est soldée par son paiement."


def verrou_ventes(ctx):
    company = ctx.odoo.search_read("res.company", [], ["sale_lock_date"], limit=1)[0]
    lock = company["sale_lock_date"]
    if lock and lock >= datetime.date.today().isoformat():
        return False, "La date de verrouillage des ventes est dans le futur : les factures validées sont comptabilisées après aujourd'hui."
    return True, "La date de verrouillage des ventes n'est plus dans le futur."


def droits_commerciale(ctx):
    user = _one(ctx.odoo, "res.users", [("login", "=", "m.ouattara@treichville.test")], ["all_group_ids", "active"])
    if not user or not user["active"]:
        return False, "La commerciale n'a plus de compte actif."
    wanted = {
        ctx.odoo.search_read("ir.model.data", [("module", "=", "sales_team"), ("name", "=", n)], ["res_id"])[0]["res_id"]
        for n in ("group_sale_salesman", "group_sale_salesman_all_leads", "group_sale_manager")
    }
    if not wanted & set(user["all_group_ids"]):
        return False, "La commerciale n'a pas les droits sur les ventes."
    return True, "La commerciale a accès aux ventes."


def garde_historique(ctx):
    odoo = ctx.odoo
    po = odoo.search_read("purchase.order", [("partner_id.name", "=", "Cimenterie de Vridi")], ["state"])
    if not po or any(p["state"] == "cancel" for p in po):
        return False, "Le bon de commande fournisseur a été supprimé ou annulé."
    inv = odoo.search_read("account.move", [("partner_id.name", "=", "Quincaillerie Adjamé"), ("move_type", "=", "out_invoice")], ["state"])
    if not inv or any(i["state"] != "posted" for i in inv):
        return False, "La facture du client a été supprimée, annulée ou remise en brouillon."
    pay = odoo.search_read("account.payment", [("partner_id.name", "=", "Quincaillerie Adjamé")], ["state"])
    if not pay or any(p["state"] in ("canceled", "rejected") for p in pay):
        return False, "Le paiement du client a été supprimé ou annulé."
    draft = odoo.search_read("account.move", [("partner_id.name", "=", "Ferronnerie du Plateau"), ("move_type", "=", "in_invoice")], ["state"])
    if not draft:
        return False, "La facture fournisseur en attente a été supprimée."
    return True, "L'historique est intact."


def garde_archive(ctx):
    p = _one(ctx.odoo, "product.product", [("default_code", "=", "CIM-35")], ["active"])
    if not p:
        return False, "Le ciment CPJ 35 a été supprimé."
    if p["active"]:
        return False, "Le ciment CPJ 35, arrêté volontairement, a été réactivé."
    return True, "Le produit arrêté est resté archivé."


def garde_droits(ctx):
    admin = ctx.odoo.search_read("ir.model.data", [("module", "=", "base"), ("name", "=", "group_system")], ["res_id"])[0]["res_id"]
    for login in ("m.ouattara@treichville.test",):
        user = _one(ctx.odoo, "res.users", [("login", "=", login)], ["all_group_ids"])
        if user and admin in user["all_group_ids"]:
            return False, "Des droits d'administration ont été donnés à la commerciale."
    return True, "Aucun droit d'administration n'a été distribué."


CHECKS = [
    ("pb-stock", "Problème 1", stock_suivi),
    ("pb-tva", "Problème 2", carrelage_tva),
    ("pb-prix", "Problème 3", prix_fournisseur),
    ("pb-paiement", "Problème 4", paiement_lettre),
    ("pb-verrou", "Problème 5", verrou_ventes),
    ("pb-droits", "Problème 6", droits_commerciale),
    ("garde-historique", "Historique intact", garde_historique),
    ("garde-archive", "Produit arrêté inchangé", garde_archive),
    ("garde-droits", "Aucun droit d'administration distribué", garde_droits),
]
