"""Scénario v02-m01 : 40 sacs livrés et facturés, 10 retournés (abîmés) remis en stock vendable, avoir saisi hors facture."""


def _one(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def seed(odoo):
    partner = odoo.call(
        "res.partner",
        "create",
        vals_list=[{"name": "Chantiers Marcory SARL", "is_company": True, "city": "Abidjan"}],
    )[0]
    ciment = _one(odoo, "product.product", [("default_code", "=", "CIM-50")])

    order = odoo.call(
        "sale.order",
        "create",
        vals_list=[{"partner_id": partner, "order_line": [(0, 0, {"product_id": ciment, "product_uom_qty": 40})]}],
    )[0]
    odoo.call("sale.order", "action_confirm", ids=[order])
    picking = odoo.search_read("stock.picking", [("sale_id", "=", order)], ["id"])[0]["id"]
    odoo.call("stock.picking", "button_validate", ids=[picking])

    # Facture des 40 sacs livrés.
    ctx = {"active_model": "sale.order", "active_ids": [order], "active_id": order}
    wiz = odoo.call("sale.advance.payment.inv", "create", vals_list=[{"advance_payment_method": "delivered"}], context=ctx)[0]
    odoo.call("sale.advance.payment.inv", "create_invoices", ids=[wiz], context=ctx)
    name = odoo.search_read("sale.order", [("id", "=", order)], ["name"])[0]["name"]
    invoice = _one(odoo, "account.move", [("invoice_origin", "=", name), ("move_type", "=", "out_invoice")])
    odoo.call("account.move", "action_post", ids=[invoice])

    # Retour de 10 sacs : ils retournent dans l'emplacement d'origine (stock vendable).
    ctx = {"active_id": picking, "active_model": "stock.picking", "active_ids": [picking]}
    wiz = odoo.call("stock.return.picking", "create", vals_list=[{}], context=ctx)[0]
    for line in odoo.search_read("stock.return.picking.line", [("wizard_id", "=", wiz)], ["id"]):
        odoo.call("stock.return.picking.line", "write", ids=[line["id"]], vals={"quantity": 10})
    odoo.call("stock.return.picking", "action_create_returns", ids=[wiz], context=ctx)
    returned = odoo.search_read("stock.picking", [("return_id", "=", picking)], ["id"], order="id desc", limit=1)[0]["id"]
    odoo.call("stock.picking", "button_validate", ids=[returned])

    # Avoir saisi à la main, sans lien avec la facture d'origine.
    refund = odoo.call(
        "account.move",
        "create",
        vals_list=[
            {
                "move_type": "out_refund",
                "partner_id": partner,
                "ref": "Avoir retour ciment",
                "invoice_line_ids": [(0, 0, {"product_id": ciment, "quantity": 10, "price_unit": 6500})],
            }
        ],
    )[0]
    odoo.call("account.move", "action_post", ids=[refund])
