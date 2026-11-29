"""Bonne correction de v02-m01 : rebut des 10 sacs, avoir isolé annulé puis recréé depuis la facture."""

PARTNER = "Chantiers Marcory SARL"


def solve(odoo):
    ciment = odoo.search_read("product.product", [("default_code", "=", "CIM-50")], ["id"])[0]["id"]
    lot_stock = odoo.search_read("stock.warehouse", [], ["lot_stock_id"], limit=1)[0]["lot_stock_id"][0]
    scrap = odoo.call(
        "stock.scrap", "create", vals_list=[{"product_id": ciment, "scrap_qty": 10, "location_id": lot_stock}]
    )[0]
    odoo.call("stock.scrap", "action_validate", ids=[scrap])

    isolated = odoo.search_read(
        "account.move",
        [("partner_id.name", "=", PARTNER), ("move_type", "=", "out_refund"), ("reversed_entry_id", "=", False)],
        ["id"],
    )
    for move in isolated:
        odoo.call("account.move", "button_draft", ids=[move["id"]])
        odoo.call("account.move", "button_cancel", ids=[move["id"]])

    inv = odoo.search_read(
        "account.move", [("partner_id.name", "=", PARTNER), ("move_type", "=", "out_invoice")], ["id", "journal_id"]
    )[0]
    ctx = {"active_model": "account.move", "active_ids": [inv["id"]], "active_id": inv["id"]}
    wiz = odoo.call(
        "account.move.reversal",
        "create",
        vals_list=[{"reason": "Retour de 10 sacs de ciment", "journal_id": inv["journal_id"][0]}],
        context=ctx,
    )[0]
    odoo.call("account.move.reversal", "refund_moves", ids=[wiz], context=ctx)
    credit = odoo.search_read(
        "account.move", [("reversed_entry_id", "=", inv["id"])], ["id"], order="id desc", limit=1
    )[0]["id"]
    for line in odoo.search_read(
        "account.move.line", [("move_id", "=", credit), ("display_type", "=", "product")], ["id"]
    ):
        odoo.call("account.move.line", "write", ids=[line["id"]], vals={"quantity": 10})
    odoo.call("account.move", "action_post", ids=[credit])
