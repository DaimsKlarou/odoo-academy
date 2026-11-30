"""Bonne réalisation de siteweb-deb-1."""


def solve(odoo):
    website = odoo.search_read("website", [], ["id"], limit=1)[0]["id"]
    odoo.call("website", "write", ids=[website], vals={"name": "Atelier Kenté"})
    company = odoo.search_read("res.company", [], ["id"], limit=1)[0]["id"]
    odoo.call("res.company", "write", ids=[company], vals={"email": "contact@atelier-kente.example.test", "phone": "+225 27 22 00 00 10"})
    odoo.call("website", "new_page", name="À propos", add_menu=True, context={"website_id": website})
    page = odoo.search_read("website.page", [("url", "ilike", "propos")], ["id"])[0]["id"]
    odoo.call("website.page", "write", ids=[page], vals={"is_published": True})
    products = [p["id"] for p in odoo.search_read("product.template", [("default_code", "in", ["PAG-KEN", "SAC-RAP", "COU-BRO"])], ["id"])]
    odoo.call("product.template", "write", ids=products, vals={"is_published": True})

    invoice = odoo.search_read("account.move", [("partner_id.name", "=", "Awa Gnahoré"), ("move_type", "=", "out_invoice")], ["id", "journal_id"])[0]
    ctx = {"active_model": "account.move", "active_ids": [invoice["id"]], "active_id": invoice["id"]}
    wizard = odoo.call(
        "account.move.reversal", "create",
        vals_list=[{"reason": "Commande annulée par la cliente", "journal_id": invoice["journal_id"][0]}], context=ctx,
    )[0]
    odoo.call("account.move.reversal", "refund_moves", ids=[wizard], context=ctx)
    credit = odoo.search_read("account.move", [("reversed_entry_id", "=", invoice["id"])], ["id"], order="id desc", limit=1)[0]["id"]
    odoo.call("account.move", "action_post", ids=[credit])
    pctx = {"active_model": "account.move", "active_ids": [credit], "active_id": credit}
    reg = odoo.call("account.payment.register", "create", vals_list=[{}], context=pctx)[0]
    odoo.call("account.payment.register", "action_create_payments", ids=[reg], context=pctx)
