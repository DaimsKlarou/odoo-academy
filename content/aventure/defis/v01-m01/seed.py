"""Scénario v01-m01 : une commande livrée avec un retour de 20 sacs, facturée sur les quantités commandées."""


def _one(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def seed(odoo):
    partner = _one(odoo, "res.partner", [("name", "=", "BTP Cocody SARL")])
    ciment = _one(odoo, "product.product", [("default_code", "=", "CIM-50")])
    fer = _one(odoo, "product.product", [("default_code", "=", "FER-10")])

    order = odoo.call(
        "sale.order",
        "create",
        vals_list=[
            {
                "partner_id": partner,
                "order_line": [
                    (0, 0, {"product_id": ciment, "product_uom_qty": 100}),
                    (0, 0, {"product_id": fer, "product_uom_qty": 50}),
                ],
            }
        ],
    )[0]
    odoo.call("sale.order", "action_confirm", ids=[order])

    picking = odoo.search_read("stock.picking", [("sale_id", "=", order)], ["id"])[0]["id"]
    odoo.call("stock.picking", "button_validate", ids=[picking])

    # Retour de 20 sacs de ciment à la livraison.
    ctx = {"active_id": picking, "active_model": "stock.picking", "active_ids": [picking]}
    wizard = odoo.call("stock.return.picking", "create", vals_list=[{}], context=ctx)[0]
    lines = odoo.search_read("stock.return.picking.line", [("wizard_id", "=", wizard)], ["id", "product_id"])
    for line in lines:
        qty = 20 if line["product_id"][0] == ciment else 0
        odoo.call("stock.return.picking.line", "write", ids=[line["id"]], vals={"quantity": qty})
    odoo.call("stock.return.picking", "action_create_returns", ids=[wizard], context=ctx)
    returned = odoo.search_read(
        "stock.picking", [("return_id", "=", picking)], ["id"], order="id desc", limit=1
    )[0]["id"]
    odoo.call("stock.picking", "button_validate", ids=[returned])

    # Facturation sur les quantités commandées : les 100 sacs sont facturés malgré le retour.
    ctx = {"active_model": "sale.order", "active_ids": [order], "active_id": order}
    inv_wizard = odoo.call(
        "sale.advance.payment.inv", "create", vals_list=[{"advance_payment_method": "delivered"}], context=ctx
    )[0]
    odoo.call("sale.advance.payment.inv", "create_invoices", ids=[inv_wizard], context=ctx)
    invoice = odoo.search_read(
        "account.move", [("invoice_origin", "ilike", "S0"), ("move_type", "=", "out_invoice")], ["id"], limit=1
    )[0]["id"]
    odoo.call("account.move", "action_post", ids=[invoice])
