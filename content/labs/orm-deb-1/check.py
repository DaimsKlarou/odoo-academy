"""Correcteur du lab orm-deb-1 (exécuté par l'API, hors du lab).

Les résultats attendus sont recalculés à partir des données du lab (pas de valeur figée) : toute façon légitime de
les obtenir est acceptée (action serveur, champ calculé, etc.). Les « garde- » protègent les données qu'il ne
fallait pas toucher.
"""

from app.labs.odoo_client import OdooError

ALL = {"active_test": False}
COURANTS = [
    "Sirop contre la toux 100 ml", "Compresses stériles (boîte de 20)", "Thermomètre frontal",
    "Gel hydroalcoolique 500 ml", "Vitamine C 500 mg (tube de 20)", "Pansements assortis (boîte de 40)",
    "Sérum physiologique (boîte de 20 unidoses)",
]  # fmt: skip
CLIENTS = [
    "Clinique Les Lauriers", "Centre de santé de Yopougon", "Mme Fatou Cissé", "Dispensaire d'Abobo",
    "M. Yves N'Guessan", "Pharmacie du Port", "Mme Rose Aka",
]  # fmt: skip
COMMANDES_CONFIRMEES = 16  # 5 + 4 + 3 + 2 + 1 + 1


def _confirmed_counts(odoo):
    counts = {}
    for order in odoo.search_read("sale.order", [("state", "=", "sale")], ["partner_id"]):
        counts[order["partner_id"][0]] = counts.get(order["partner_id"][0], 0) + 1
    return counts


def archivage(ctx):
    anciens = ctx.odoo.search_read("product.product", [("name", "like", "[ANCIEN]")], ["active"], context=ALL)
    if not anciens:
        return False, "Les articles « [ANCIEN] » ont été supprimés : il fallait les archiver, pas les supprimer."
    actifs = [a for a in anciens if a["active"]]
    if actifs:
        return False, f"{len(actifs)} article(s) « [ANCIEN] » sont encore actifs sur {len(anciens)}."
    return True, f"Les {len(anciens)} anciens articles sont archivés (et non supprimés)."


def clients_fideles(ctx):
    tags = ctx.odoo.search_read("res.partner.category", [("name", "ilike", "fid")], ["id"])
    if not tags:
        return False, "L'étiquette « Client fidèle » n'existe pas."
    counts = _confirmed_counts(ctx.odoo)
    attendus = {pid for pid, n in counts.items() if n >= 3}
    tagged = {p["id"] for p in ctx.odoo.search_read("res.partner", [("category_id", "in", [t["id"] for t in tags])], ["id"])}
    manquants, en_trop = attendus - tagged, tagged - attendus
    if manquants:
        return False, f"{len(manquants)} client(s) ayant au moins 3 commandes confirmées n'ont pas l'étiquette."
    if en_trop:
        return False, f"{len(en_trop)} client(s) portent l'étiquette sans avoir 3 commandes confirmées (les devis ne comptent pas)."
    return True, f"{len(attendus)} clients fidèles étiquetés, et eux seuls."


def _product(odoo):
    vals = {"name": "Produit de contrôle (correcteur)", "type": "consu", "list_price": 1000, "standard_price": 600}
    return odoo.call("product.product", "create", vals_list=[vals])[0]


def _cleanup(odoo, order, product):
    for method, kwargs in (("action_cancel", {"context": {"disable_cancel_warning": True}}), ("unlink", {})):
        if order:
            try:
                odoo.call("sale.order", method, ids=[order], **kwargs)
            except OdooError:
                pass
    try:
        odoo.call("product.product", "unlink", ids=[product])
    except OdooError:
        odoo.call("product.product", "write", ids=[product], vals={"active": False})


def champ_calcule(ctx):
    odoo = ctx.odoo
    fields = odoo.search_read(
        "ir.model.fields", [("model", "=", "res.partner"), ("name", "=", "x_nb_commandes")], ["ttype", "compute"]
    )
    if not fields:
        return False, "Le champ x_nb_commandes n'existe pas sur les clients."
    if not fields[0]["compute"]:
        return False, "Le champ x_nb_commandes existe mais n'est pas calculé : il doit compter les commandes tout seul."
    counts = _confirmed_counts(odoo)
    rows = odoo.search_read("res.partner", [("id", "in", list(counts))], ["x_nb_commandes"])
    wrong = [r for r in rows if r["x_nb_commandes"] != counts[r["id"]]]
    if wrong:
        return False, f"x_nb_commandes est faux sur {len(wrong)} client(s) : seules les commandes confirmées comptent."
    # Le champ doit rester juste quand une nouvelle commande est confirmée (dépendances correctes).
    partner = odoo.search_read("res.partner", [("name", "=", "Mme Rose Aka")], ["id"], limit=1)[0]["id"]
    product, order = _product(odoo), None
    try:
        order = odoo.call(
            "sale.order",
            "create",
            vals_list=[{"partner_id": partner, "order_line": [(0, 0, {"product_id": product, "product_uom_qty": 1})]}],
        )[0]
        odoo.call("sale.order", "action_confirm", ids=[order])
        value = odoo.search_read("res.partner", [("id", "=", partner)], ["x_nb_commandes"])[0]["x_nb_commandes"]
        if value != 1:
            return False, "x_nb_commandes ne suit pas les nouvelles commandes confirmées : vérifiez ses dépendances."
        return True, "Le champ calculé est juste et se met à jour à chaque confirmation."
    finally:
        _cleanup(odoo, order, product)


def catalogue_intact(ctx):
    actifs = ctx.odoo.search_count("product.product", [("name", "in", COURANTS), ("active", "=", True)])
    if actifs != len(COURANTS):
        return False, f"Seuls {actifs} articles courants sur {len(COURANTS)} sont encore actifs : trop d'articles archivés."
    return True, "Les articles courants sont intacts."


def clients_intacts(ctx):
    present = ctx.odoo.search_count("res.partner", [("name", "in", CLIENTS)], context=ALL)
    if present != len(CLIENTS):
        return False, "Des fiches clients ont été supprimées."
    confirmed = ctx.odoo.search_count("sale.order", [("state", "=", "sale")])
    if confirmed != COMMANDES_CONFIRMEES:
        return False, "Des commandes confirmées ont été modifiées ou supprimées."
    return True, "Clients et commandes intacts."


CHECKS = [
    ("archivage", "Anciens articles archivés (pas supprimés)", archivage),
    ("fideles", "Clients fidèles étiquetés, et eux seuls", clients_fideles),
    ("champ", "Champ calculé x_nb_commandes juste et à jour", champ_calcule),
    ("garde-catalogue", "Articles courants intacts", catalogue_intact),
    ("garde-clients", "Clients et commandes intacts", clients_intacts),
]
