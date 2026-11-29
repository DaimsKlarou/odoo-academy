"""Scénario v04-m01 : droit caisse retiré, codes-barres de variantes intervertis, mode Espèces détaché de la caisse."""


def _one(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def _group(odoo, name):
    return odoo.search_read("ir.model.data", [("module", "=", "point_of_sale"), ("name", "=", name)], ["res_id"])[0]["res_id"]


def seed(odoo):
    # 1) La caissière perd le droit « Point de vente : Utilisateur ».
    user = _one(odoo, "res.users", [("login", "=", "caissiere.marcory")])
    odoo.call("res.groups", "write", ids=[_group(odoo, "group_pos_user")], vals={"user_ids": [(3, user)]})

    # 2) Codes-barres des deux couleurs du pagne intervertis.
    rouge = odoo.search_read("product.product", [("default_code", "=", "PAG-ROU")], ["id", "barcode"])[0]
    bleu = odoo.search_read("product.product", [("default_code", "=", "PAG-BLE")], ["id", "barcode"])[0]
    odoo.call("product.product", "write", ids=[rouge["id"], bleu["id"]], vals={"barcode": False})
    odoo.call("product.product", "write", ids=[rouge["id"]], vals={"barcode": bleu["barcode"]})
    odoo.call("product.product", "write", ids=[bleu["id"]], vals={"barcode": rouge["barcode"]})

    # 3) Le mode de paiement en espèces est retiré de la configuration du point de vente.
    config = _one(odoo, "pos.config", [("name", "=", "Boutique Marcory")])
    cash = _one(odoo, "pos.payment.method", [("is_cash_count", "=", True), ("config_ids", "in", [config])])
    odoo.call("pos.config", "write", ids=[config], vals={"payment_method_ids": [(3, cash)]})
