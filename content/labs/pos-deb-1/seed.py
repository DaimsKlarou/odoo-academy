"""État initial pos-deb-1 : un article pas encore vendable en caisse et un futur caissier sans droits.

La base saine du profil « pos » contient déjà la boutique de Marcory (caisse, Espèces, Carte bancaire),
le pagne wax en deux couleurs et le sac de riz parfumé 5 kg.
"""


def _xmlid(odoo, module, name):
    return odoo.search_read("ir.model.data", [("module", "=", module), ("name", "=", name)], ["res_id"])[0]["res_id"]


def seed(odoo):
    stock = odoo.search_read("stock.warehouse", [], ["lot_stock_id"], limit=1)[0]["lot_stock_id"][0]
    huile = odoo.call("product.product", "create", vals_list=[{
        "name": "Huile de palme 1 L",
        "default_code": "HUI-1",
        "barcode": "2250000300017",
        "type": "consu",
        "is_storable": True,
        "available_in_pos": False,
        "list_price": 1500,
        "standard_price": 1100,
    }])[0]
    ictx = {"inventory_mode": True}
    quant = odoo.call("stock.quant", "create", vals_list=[
        {"product_id": huile, "location_id": stock, "inventory_quantity": 60}], context=ictx)[0]
    odoo.call("stock.quant", "action_apply_inventory", ids=[quant], context=ictx)

    company = odoo.search_read("res.company", [], ["id"], limit=1)[0]["id"]
    koffi = odoo.call("res.users", "create", vals_list=[{
        "name": "Koffi Yao",
        "login": "caissier.treichville",
        "email": "caissier.treichville@example.test",
        "company_ids": [(6, 0, [company])],
        "company_id": company,
    }])[0]
    # Aucun droit sur le Point de vente au départ, même si le modèle d'utilisateur en donnait un.
    for name in ("group_pos_manager", "group_pos_user"):
        odoo.call("res.groups", "write", ids=[_xmlid(odoo, "point_of_sale", name)], vals={"user_ids": [(3, koffi)]})
