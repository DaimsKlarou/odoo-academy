"""Bonne correction de v04-m01."""


def solve(odoo):
    # 1) Rendre le droit « Point de vente : Utilisateur » (et seulement celui-là).
    user = odoo.search_read("res.users", [("login", "=", "caissiere.marcory")], ["id"])[0]["id"]
    group = odoo.search_read("ir.model.data", [("module", "=", "point_of_sale"), ("name", "=", "group_pos_user")], ["res_id"])[0]["res_id"]
    odoo.call("res.groups", "write", ids=[group], vals={"user_ids": [(4, user)]})

    # 2) Permuter les codes-barres des variantes.
    rouge = odoo.search_read("product.product", [("default_code", "=", "PAG-ROU")], ["id"])[0]["id"]
    bleu = odoo.search_read("product.product", [("default_code", "=", "PAG-BLE")], ["id"])[0]["id"]
    odoo.call("product.product", "write", ids=[rouge, bleu], vals={"barcode": False})
    odoo.call("product.product", "write", ids=[rouge], vals={"barcode": "2250000100011"})
    odoo.call("product.product", "write", ids=[bleu], vals={"barcode": "2250000100028"})

    # 3) Rattacher de nouveau le mode de paiement en espèces à la configuration.
    config = odoo.search_read("pos.config", [("name", "=", "Boutique Marcory")], ["id"])[0]["id"]
    cash = odoo.search_read("pos.payment.method", [("is_cash_count", "=", True), ("config_ids", "=", False)], ["id"])[0]["id"]
    odoo.call("pos.config", "write", ids=[config], vals={"payment_method_ids": [(4, cash)]})
