"""Bonne résolution de compta-deb-1."""


def _one(odoo, move_type, partner, untaxed):
    for m in odoo.search_read(
        "account.move",
        [("move_type", "=", move_type), ("partner_id.name", "=", partner)],
        ["id", "amount_untaxed", "journal_id"],
        order="id",
    ):
        if round(m["amount_untaxed"]) == untaxed:
            return m
    raise RuntimeError(f"pièce introuvable : {partner} {untaxed}")


def _pay(odoo, move_id):
    ctx = {"active_model": "account.move", "active_ids": [move_id], "active_id": move_id}
    wizard = odoo.call("account.payment.register", "create", vals_list=[{}], context=ctx)[0]
    odoo.call("account.payment.register", "action_create_payments", ids=[wizard], context=ctx)


def _reverse(odoo, move, quantity=None):
    ctx = {"active_model": "account.move", "active_ids": [move["id"]], "active_id": move["id"]}
    wizard = odoo.call(
        "account.move.reversal", "create", vals_list=[{"reason": "Correction", "journal_id": move["journal_id"][0]}], context=ctx
    )[0]
    odoo.call("account.move.reversal", "refund_moves", ids=[wizard], context=ctx)
    credit = odoo.search_read(
        "account.move", [("reversed_entry_id", "=", move["id"])], ["id"], order="id desc", limit=1
    )[0]["id"]
    if quantity:
        for line in odoo.search_read("account.move.line", [("move_id", "=", credit), ("display_type", "=", "product")], ["id"]):
            odoo.call("account.move.line", "write", ids=[line["id"]], vals={"quantity": quantity})
    odoo.call("account.move", "action_post", ids=[credit])


def solve(odoo):
    bill = _one(odoo, "in_invoice", "Cimenterie de Vridi", 400_000)
    odoo.call("account.move", "action_post", ids=[bill["id"]])
    _pay(odoo, bill["id"])
    _pay(odoo, _one(odoo, "out_invoice", "BTP Cocody SARL", 325_000)["id"])
    _reverse(odoo, _one(odoo, "out_invoice", "Quincaillerie Adjamé", 200_000))
    _reverse(odoo, _one(odoo, "in_invoice", "Ferronnerie du Plateau", 180_000), quantity=10)
