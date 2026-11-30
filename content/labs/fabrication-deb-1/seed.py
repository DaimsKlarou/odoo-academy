"""État initial fabrication-deb-1 : quatre ordres de fabrication de bureaux dans des états différents."""


def _id(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def _mo(odoo, product, qty, name):
    mo = odoo.call("mrp.production", "create", vals_list=[{"product_id": product, "product_qty": qty, "origin": name}])[0]
    return mo


def consume_all(odoo, mo):
    """Consomme les composants prévus (ce que fait l'interface automatiquement) avant de clôturer l'ordre."""
    for move in odoo.search_read("stock.move", [("raw_material_production_id", "=", mo)], ["id", "product_uom_qty"]):
        odoo.call("stock.move", "write", ids=[move["id"]], vals={"quantity": move["product_uom_qty"], "picked": True})


def seed(odoo):
    bureau = _id(odoo, "product.product", [("default_code", "=", "BUR-STD")])

    # Lot de 5 bureaux déjà fabriqué (terminé).
    done = _mo(odoo, bureau, 5, "Lot fabriqué")
    odoo.call("mrp.production", "action_confirm", ids=[done])
    odoo.call("mrp.production", "write", ids=[done], vals={"qty_producing": 5})
    odoo.call("mrp.production", "action_assign", ids=[done])
    consume_all(odoo, done)
    odoo.call("mrp.production", "write", ids=[done], vals={"qty_producing": 5})
    res = odoo.call("mrp.production", "button_mark_done", ids=[done])
    state = odoo.search_read("mrp.production", [("id", "=", done)], ["state"])[0]["state"]
    if state != "done":
        raise RuntimeError(f"Lot non terminé ({state}) : {res}")

    # À terminer : 10 bureaux confirmés.
    ten = _mo(odoo, bureau, 10, "Commande 10 bureaux")
    odoo.call("mrp.production", "action_confirm", ids=[ten])

    # En cours : 5 bureaux confirmés (rebut de plateaux).
    cours = _mo(odoo, bureau, 5, "Commande en cours")
    odoo.call("mrp.production", "action_confirm", ids=[cours])

    # Lancé par erreur : 30 bureaux.
    err = _mo(odoo, bureau, 30, "Lancé par erreur")
    odoo.call("mrp.production", "action_confirm", ids=[err])
