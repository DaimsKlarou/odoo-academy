"""Solution achats-deb-1."""


def _po(odoo, name):
    return odoo.search_read("purchase.order", [("partner_id.name", "=", name)], ["id"])[0]["id"]


def solve(odoo):
    po = _po(odoo, "Cimenterie de Vridi")
    odoo.call("purchase.order", "button_confirm", ids=[po])

    # Réception partielle : 150 sacs, reliquat conservé.
    picking = odoo.search_read("stock.picking", [("purchase_id", "=", po)], ["id"])[0]["id"]
    move = odoo.search_read("stock.move", [("picking_id", "=", picking)], ["id"])[0]["id"]
    odoo.call("stock.move", "write", ids=[move], vals={"quantity": 150})
    res = odoo.call("stock.picking", "button_validate", ids=[picking])
    if isinstance(res, dict) and res.get("res_model") == "stock.backorder.confirmation":
        ctx = {**res.get("context", {}), "button_validate_picking_ids": [picking]}
        wiz = odoo.call("stock.backorder.confirmation", "create", vals_list=[{"pick_ids": [(4, picking)]}], context=ctx)[0]
        odoo.call("stock.backorder.confirmation", "process", ids=[wiz], context=ctx)

    # Facture fournisseur des 150 sacs reçus.
    odoo.call("purchase.order", "action_create_invoice", ids=[po])
    bill = odoo.search_read(
        "account.move", [("invoice_line_ids.purchase_line_id.order_id", "=", po), ("move_type", "=", "in_invoice")],
        ["id", "journal_id"], order="id desc", limit=1)[0]
    odoo.call("account.move", "write", ids=[bill["id"]], vals={"invoice_date": "2026-11-20"})
    odoo.call("account.move", "action_post", ids=[bill["id"]])

    # Retour fournisseur de 10 sacs.
    ctx = {"active_id": picking, "active_model": "stock.picking", "active_ids": [picking]}
    wiz = odoo.call("stock.return.picking", "create", vals_list=[{}], context=ctx)[0]
    for line in odoo.search_read("stock.return.picking.line", [("wizard_id", "=", wiz)], ["id"]):
        odoo.call("stock.return.picking.line", "write", ids=[line["id"]], vals={"quantity": 10})
    odoo.call("stock.return.picking", "action_create_returns", ids=[wiz], context=ctx)
    ret = odoo.search_read("stock.picking", [("return_id", "=", picking)], ["id"], order="id desc", limit=1)[0]["id"]
    odoo.call("stock.picking", "button_validate", ids=[ret])

    # Avoir fournisseur de 10 sacs.
    ctx = {"active_model": "account.move", "active_ids": [bill["id"]], "active_id": bill["id"]}
    wiz = odoo.call("account.move.reversal", "create",
                    vals_list=[{"reason": "10 sacs abîmés", "journal_id": bill["journal_id"][0]}], context=ctx)[0]
    odoo.call("account.move.reversal", "refund_moves", ids=[wiz], context=ctx)
    credit = odoo.search_read("account.move", [("reversed_entry_id", "=", bill["id"])], ["id"], order="id desc", limit=1)[0]
    line = odoo.search_read("account.move.line", [("move_id", "=", credit["id"]), ("display_type", "=", "product")], ["id"])[0]
    odoo.call("account.move.line", "write", ids=[line["id"]], vals={"quantity": 10})
    odoo.call("account.move", "write", ids=[credit["id"]], vals={"invoice_date": "2026-11-22"})
    odoo.call("account.move", "action_post", ids=[credit["id"]])

    odoo.call("purchase.order", "button_cancel", ids=[_po(odoo, "Ferronnerie du Plateau")])
