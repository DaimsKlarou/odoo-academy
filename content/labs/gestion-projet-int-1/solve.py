"""Solution gestion-projet-int-1 : chaque camion devient un emplacement mobile du dépôt."""

from datetime import date, timedelta


def _xmlid(odoo, module, name):
    return odoo.search_read("ir.model.data", [("module", "=", module), ("name", "=", name)], ["res_id"])[0]["res_id"]


def solve(odoo):
    company = odoo.search_read("res.company", [], ["id"], limit=1)[0]["id"]
    wh = odoo.search_read("stock.warehouse", [], ["id", "lot_stock_id", "view_location_id"], limit=1)[0]
    stock, view = wh["lot_stock_id"][0], wh["view_location_id"][0]
    customers = odoo.search_read("stock.location", [("usage", "=", "customer")], ["id"], limit=1)[0]["id"]
    yaourt = odoo.search_read("product.product", [("default_code", "=", "YAO-1")], ["id", "uom_id"])[0]

    # 1. Réglages de l'Inventaire.
    settings = odoo.call("res.config.settings", "create", vals_list=[
        {"group_stock_multi_locations": True, "group_stock_adv_location": True}])[0]
    odoo.call("res.config.settings", "execute", ids=[settings])

    # 2. « Camions » (Vue) regroupe deux emplacements internes.
    camions = odoo.call("stock.location", "create", vals_list=[{"name": "Camions", "usage": "view", "location_id": view}])[0]
    camion1, _camion2 = odoo.call("stock.location", "create", vals_list=[
        {"name": "Camion 01", "usage": "internal", "location_id": camions},
        {"name": "Camion 02", "usage": "internal", "location_id": camions},
    ])

    # 3. Type d'opération de chargement.
    chargement = odoo.call("stock.picking.type", "create", vals_list=[{
        "name": "Chargement camion", "code": "internal", "sequence_code": "CHG", "warehouse_id": wh["id"],
        "default_location_src_id": stock, "default_location_dest_id": camion1,
    }])[0]

    # 4. Chargement du matin : 40 yaourts.
    picking = odoo.call("stock.picking", "create", vals_list=[{
        "picking_type_id": chargement, "location_id": stock, "location_dest_id": camion1,
        "move_ids": [(0, 0, {"product_id": yaourt["id"], "product_uom_qty": 40, "product_uom": yaourt["uom_id"][0],
                             "location_id": stock, "location_dest_id": camion1})],
    }])[0]
    odoo.call("stock.picking", "action_confirm", ids=[picking])
    odoo.call("stock.picking", "action_assign", ids=[picking])
    odoo.call("stock.picking", "button_validate", ids=[picking])

    # 5. Route « dépôt → camions » et règle min/max sur le Camion 01.
    route = odoo.call("stock.route", "create", vals_list=[{
        "name": "Réassort des camions", "warehouse_selectable": True, "warehouse_ids": [(6, 0, [wh["id"]])],
        "rule_ids": [(0, 0, {"name": "Dépôt → Camions", "action": "pull", "procure_method": "make_to_stock",
                             "picking_type_id": chargement, "location_src_id": stock, "location_dest_id": camions})],
    }])[0]
    odoo.call("stock.warehouse.orderpoint", "create", vals_list=[{
        "product_id": yaourt["id"], "location_id": camion1, "warehouse_id": wh["id"],
        "product_min_qty": 20, "product_max_qty": 60, "route_id": route,
    }])

    # 6. Caisse du camion : un type d'opération qui sort du camion, ses espèces, le Mobile Money.
    def journal(name, code, kind):
        return odoo.call("account.journal", "create", vals_list=[{"name": name, "code": code, "type": kind, "company_id": company}])[0]

    ventes_camion = odoo.call("stock.picking.type", "create", vals_list=[{
        "name": "Ventes Camion 01", "code": "outgoing", "sequence_code": "VC1", "warehouse_id": wh["id"],
        "default_location_src_id": camion1, "default_location_dest_id": customers,
    }])[0]
    cash = odoo.call("pos.payment.method", "create", vals_list=[
        {"name": "Espèces Camion 01", "journal_id": journal("Caisse Camion 01", "CC1", "cash")}])[0]
    momo = odoo.call("pos.payment.method", "create", vals_list=[
        {"name": "Mobile Money", "journal_id": journal("Mobile Money", "MOMO", "bank")}])[0]
    odoo.call("pos.config", "create", vals_list=[{
        "name": "Caisse Camion 01", "picking_type_id": ventes_camion, "payment_method_ids": [(6, 0, [cash, momo])],
    }])

    # 7. Promotion datée de -10 % sur le yaourt nature, en ventes et en caisse.
    today = date.today()
    odoo.call("loyalty.program", "create", vals_list=[{
        "name": "Yaourt nature -10 %", "program_type": "promotion", "trigger": "auto", "applies_on": "current",
        "date_from": today.isoformat(), "date_to": (today + timedelta(days=30)).isoformat(),
        "sale_ok": True, "pos_ok": True,
        "rule_ids": [(0, 0, {"product_ids": [(6, 0, [yaourt["id"]])], "minimum_qty": 1})],
        "reward_ids": [(0, 0, {"reward_type": "discount", "discount": 10, "discount_mode": "percent",
                               "discount_applicability": "specific", "discount_product_ids": [(6, 0, [yaourt["id"]])]})],
    }])

    # 8. Inventaire du soir : 31 yaourts restent dans le Camion 01.
    ictx = {"inventory_mode": True}
    quant = odoo.search_read("stock.quant", [("product_id", "=", yaourt["id"]), ("location_id", "=", camion1)], ["id"])[0]["id"]
    odoo.call("stock.quant", "write", ids=[quant], vals={"inventory_quantity": 31}, context=ictx)
    odoo.call("stock.quant", "action_apply_inventory", ids=[quant], context=ictx)
