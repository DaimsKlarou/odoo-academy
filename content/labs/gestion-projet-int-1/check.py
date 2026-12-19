"""Correcteur gestion-projet-int-1 (exécuté par l'API, hors du lab).

On contrôle le résultat dans la base, pas le chemin suivi : toute configuration légitime doit passer.
Stock initial du dépôt : 500 yaourts nature 1 L (YAO-1), 300 laits caillés, 200 jus de bissap.
"""

CTX = {"active_test": False}


def _xmlid(odoo, module, name):
    return odoo.search_read("ir.model.data", [("module", "=", module), ("name", "=", name)], ["res_id"])[0]["res_id"]


def _warehouse(odoo):
    return odoo.search_read("stock.warehouse", [], ["lot_stock_id", "view_location_id"], limit=1)[0]


def _location(odoo, name):
    rows = odoo.search_read("stock.location", [("name", "=ilike", name)], ["id", "usage", "location_id", "active"], context=CTX)
    return rows[0] if rows else None


def _yaourt(odoo):
    return odoo.search_read("product.product", [("default_code", "=", "YAO-1")], ["id"], context=CTX)[0]["id"]


def reglages(ctx):
    user_group = ctx.odoo.search_read(
        "res.groups", [("id", "=", _xmlid(ctx.odoo, "base", "group_user"))], ["all_implied_ids"])[0]["all_implied_ids"]
    missing = [label for xmlid, label in (("group_stock_multi_locations", "Emplacements de stockage"),
                                          ("group_adv_location", "Routes en plusieurs étapes"))
               if _xmlid(ctx.odoo, "stock", xmlid) not in user_group]
    if missing:
        return False, "Réglage(s) de l'Inventaire à activer : " + ", ".join(missing) + "."
    return True, "Emplacements de stockage et routes en plusieurs étapes activés."


def camions(ctx):
    c1, c2 = _location(ctx.odoo, "Camion 01"), _location(ctx.odoo, "Camion 02")
    if not c1 or not c2:
        return False, "Il manque l'emplacement « Camion 01 » ou « Camion 02 »."
    if c1["usage"] != "internal" or c2["usage"] != "internal":
        return False, "Un camion contient du stock : il doit être un emplacement interne."
    if not c1["location_id"] or c1["location_id"] != c2["location_id"]:
        return False, "Les deux camions doivent être rangés sous le même emplacement « Camions »."
    parent = ctx.odoo.search_read("stock.location", [("id", "=", c1["location_id"][0])], ["name", "usage"])[0]
    if parent["usage"] != "view":
        return False, f"« {parent['name']} » regroupe les camions sans contenir de stock : il doit être de type Virtuel."
    inside = ctx.odoo.search_count("stock.location", [("id", "=", parent["id"]), ("id", "child_of", _warehouse(ctx.odoo)["view_location_id"][0])])
    if not inside:
        return False, f"« {parent['name']} » doit se trouver dans le dépôt de Vridi."
    return True, f"Camion 01 et Camion 02 rangés sous « {parent['name']} » (type Virtuel)."


def chargement(ctx):
    stock = _warehouse(ctx.odoo)["lot_stock_id"][0]
    rows = ctx.odoo.search_read(
        "stock.picking.type", [("code", "=", "internal"), ("name", "ilike", "chargement")], ["name", "default_location_src_id"])
    if not rows:
        return False, "Aucun type d'opération « Chargement camion » de type transfert interne."
    if not any(r["default_location_src_id"] and r["default_location_src_id"][0] == stock for r in rows):
        return False, "Le chargement doit partir par défaut du stock du dépôt."
    return True, "Type d'opération « Chargement camion » créé, depuis le stock du dépôt."


def charge_du_matin(ctx):
    c1 = _location(ctx.odoo, "Camion 01")
    if not c1:
        return False, "Le Camion 01 n'existe pas encore."
    stock = _warehouse(ctx.odoo)["lot_stock_id"][0]
    moves = ctx.odoo.search_read(
        "stock.move",
        [("product_id", "=", _yaourt(ctx.odoo)), ("state", "=", "done"), ("location_dest_id", "=", c1["id"]),
         ("location_id", "child_of", stock), ("is_inventory", "=", False)],
        ["quantity"],
    )
    loaded = sum(m["quantity"] for m in moves)
    if loaded < 40:
        return False, f"{loaded:g} yaourts nature chargés dans le Camion 01 au lieu de 40 (transfert validé depuis le dépôt)."
    return True, f"Chargement validé : {loaded:g} yaourts nature partis du dépôt vers le Camion 01."


def reassort(ctx):
    c1 = _location(ctx.odoo, "Camion 01")
    if not c1:
        return False, "Le Camion 01 n'existe pas encore."
    points = ctx.odoo.search_read(
        "stock.warehouse.orderpoint",
        [("location_id", "=", c1["id"]), ("product_id", "=", _yaourt(ctx.odoo))],
        ["product_min_qty", "product_max_qty", "rule_ids"],
    )
    if not points:
        return False, "Aucune règle de réassort du yaourt nature sur le Camion 01."
    point = points[0]
    if round(point["product_min_qty"]) != 20 or round(point["product_max_qty"]) != 60:
        return False, f"Règle min {point['product_min_qty']:g} / max {point['product_max_qty']:g} au lieu de 20 / 60."
    stock = _warehouse(ctx.odoo)["lot_stock_id"][0]
    feeding = ctx.odoo.search_count(
        "stock.rule", [("id", "in", point["rule_ids"]), ("location_src_id", "child_of", stock)])
    if not feeding:
        return False, "La règle existe, mais aucune route ne dit à Odoo d'alimenter le Camion 01 depuis le stock du dépôt."
    return True, "Réassort 20 / 60 du Camion 01, alimenté depuis le stock du dépôt."


def caisse(ctx):
    c1 = _location(ctx.odoo, "Camion 01")
    rows = ctx.odoo.search_read("pos.config", [("name", "ilike", "camion 01")], ["picking_type_id", "payment_method_ids"])
    if not rows:
        return False, "Aucune caisse « Caisse Camion 01 »."
    config = rows[0]
    source = ctx.odoo.search_read(
        "stock.picking.type", [("id", "=", config["picking_type_id"][0])], ["default_location_src_id"])[0]["default_location_src_id"]
    if not c1 or not source or source[0] != c1["id"]:
        return False, "Les ventes de la caisse ne sortent pas du stock du Camion 01 (type d'opération de la caisse)."
    methods = ctx.odoo.search_read(
        "pos.payment.method", [("id", "in", config["payment_method_ids"])], ["name", "type", "config_ids"])
    cash = [m for m in methods if m["type"] == "cash"]
    if not cash or any(len(m["config_ids"]) > 1 for m in cash):
        return False, "La caisse du camion doit avoir ses propres espèces."
    if not any(m["type"] == "bank" and "mobile" in m["name"].lower() for m in methods):
        return False, "Le Mobile Money (mode de paiement de type banque) manque à la caisse du camion."
    return True, "Caisse Camion 01 : ventes sorties du camion, espèces propres et Mobile Money."


def promotion(ctx):
    yaourt = _yaourt(ctx.odoo)
    programs = ctx.odoo.search_read(
        "loyalty.program", [("program_type", "=", "promotion")],
        ["name", "date_from", "date_to", "sale_ok", "pos_ok", "rule_ids", "reward_ids"])
    for program in programs:
        rewards = ctx.odoo.search_read(
            "loyalty.reward",
            [("id", "in", program["reward_ids"]), ("reward_type", "=", "discount"), ("discount_mode", "=", "percent")],
            ["discount", "discount_applicability", "discount_product_ids"],
        )
        rewards = [r for r in rewards if round(r["discount"]) == 10]
        if not rewards:
            continue
        on_rule = ctx.odoo.search_count("loyalty.rule", [("id", "in", program["rule_ids"]), ("product_ids", "in", [yaourt])])
        on_reward = any(yaourt in r["discount_product_ids"] for r in rewards)
        if not (on_rule or on_reward):
            continue
        if not (program["date_from"] and program["date_to"]):
            return False, f"La promotion « {program['name']} » n'a pas de date de début et de fin."
        if not (program["sale_ok"] and program["pos_ok"]):
            return False, f"La promotion « {program['name']} » doit valoir en Ventes et au Point de vente."
        return True, f"Promotion « {program['name']} » : -10 % sur le yaourt nature, datée, en ventes et en caisse."
    return False, "Aucune promotion de -10 % sur le yaourt nature 1 L."


def inventaire_du_soir(ctx):
    c1 = _location(ctx.odoo, "Camion 01")
    if not c1:
        return False, "Le Camion 01 n'existe pas encore."
    yaourt = _yaourt(ctx.odoo)
    quants = ctx.odoo.search_read("stock.quant", [("location_id", "=", c1["id"]), ("product_id", "=", yaourt)], ["quantity"])
    qty = sum(q["quantity"] for q in quants)
    if round(qty) != 31:
        return False, f"Le Camion 01 contient {qty:g} yaourts nature au lieu de 31."
    adjusted = ctx.odoo.search_count(
        "stock.move", [("product_id", "=", yaourt), ("state", "=", "done"), ("is_inventory", "=", True),
                       "|", ("location_id", "=", c1["id"]), ("location_dest_id", "=", c1["id"])])
    if not adjusted:
        return False, "Le stock du camion doit être corrigé par un inventaire, pas par un autre mouvement."
    return True, "Inventaire du soir appliqué : 31 yaourts nature à bord du Camion 01."


def garde_conservation(ctx):
    products = ctx.odoo.search_read(
        "product.product", [("default_code", "in", ["YAO-1", "LCS-05", "BIS-1"])], ["active"], context=CTX)
    if len(products) < 3 or not all(p["active"] for p in products):
        return False, "Un article a été supprimé ou archivé."
    stock = _warehouse(ctx.odoo)["lot_stock_id"][0]
    if not ctx.odoo.search_count("stock.location", [("id", "=", stock), ("active", "=", True)]):
        return False, "Le stock du dépôt a été archivé."
    return True, "Articles et dépôt conservés."


CHECKS = [
    ("reglages", "Emplacements et routes activés", reglages),
    ("camions", "Camions rangés sous un emplacement Virtuel", camions),
    ("chargement", "Type d'opération « Chargement camion »", chargement),
    ("charge-du-matin", "Chargement du Camion 01 validé", charge_du_matin),
    ("reassort", "Réassort automatique du Camion 01", reassort),
    ("caisse", "Caisse du Camion 01", caisse),
    ("promotion", "Promotion -10 % datée", promotion),
    ("inventaire-du-soir", "Inventaire du soir du Camion 01", inventaire_du_soir),
    ("garde-conservation", "Rien n'a été supprimé", garde_conservation),
]
