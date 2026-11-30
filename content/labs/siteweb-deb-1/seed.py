"""État initial : commande web payée et facturée d'une cliente (à rembourser). Données fictives."""


def _one(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def seed(odoo):
    partner = _one(odoo, "res.partner", [("name", "=", "Awa Gnahoré")])
    product = odoo.search_read("product.product", [("default_code", "=", "COU-BRO"), ("active", "in", [True, False])], ["id"], limit=1)[0]["id"]
    website = _one(odoo, "website", [])
    order = odoo.call(
        "sale.order",
        "create",
        vals_list=[{"partner_id": partner, "website_id": website, "order_line": [(0, 0, {"product_id": product, "product_uom_qty": 1})]}],
    )[0]
    odoo.call("sale.order", "action_confirm", ids=[order])
    ctx = {"active_model": "sale.order", "active_ids": [order], "active_id": order}
    wizard = odoo.call("sale.advance.payment.inv", "create", vals_list=[{"advance_payment_method": "delivered"}], context=ctx)[0]
    odoo.call("sale.advance.payment.inv", "create_invoices", ids=[wizard], context=ctx)
    invoice = odoo.search_read("account.move", [("partner_id", "=", partner), ("move_type", "=", "out_invoice")], ["id"], limit=1)[0]["id"]
    odoo.call("account.move", "action_post", ids=[invoice])
    ictx = {"active_model": "account.move", "active_ids": [invoice], "active_id": invoice}
    reg = odoo.call("account.payment.register", "create", vals_list=[{}], context=ictx)[0]
    odoo.call("account.payment.register", "action_create_payments", ids=[reg], context=ictx)
