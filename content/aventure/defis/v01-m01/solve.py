"""Bonne correction de v01-m01 : avoir sur les sacs retournés, puis politique de facturation du ciment."""


def solve(odoo):
    found = odoo.search_read(
        "account.move",
        [("partner_id.name", "=", "BTP Cocody SARL"), ("move_type", "=", "out_invoice")],
        ["id", "journal_id"],
    )[0]
    invoice, journal = found["id"], found["journal_id"][0]
    ctx = {"active_model": "account.move", "active_ids": [invoice], "active_id": invoice}
    wizard = odoo.call(
        "account.move.reversal",
        "create",
        vals_list=[{"reason": "Retour de 20 sacs de ciment", "journal_id": journal}],
        context=ctx,
    )[0]
    odoo.call("account.move.reversal", "refund_moves", ids=[wizard], context=ctx)
    credit = odoo.search_read(
        "account.move", [("reversed_entry_id", "=", invoice)], ["id", "invoice_line_ids"], order="id desc", limit=1
    )[0]
    for line in odoo.search_read("account.move.line", [("move_id", "=", credit["id"]), ("display_type", "=", "product")], ["id", "product_id"]):
        qty = 20 if "Ciment" in str(line["product_id"]) else 0
        if qty:
            odoo.call("account.move.line", "write", ids=[line["id"]], vals={"quantity": qty})
        else:
            odoo.call("account.move.line", "unlink", ids=[line["id"]])
    odoo.call("account.move", "action_post", ids=[credit["id"]])
    ciment = odoo.search_read("product.product", [("default_code", "=", "CIM-50")], ["product_tmpl_id"])[0]
    odoo.call("product.template", "write", ids=[ciment["product_tmpl_id"][0]], vals={"invoice_policy": "delivery"})
