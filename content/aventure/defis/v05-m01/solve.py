"""Bonne correction de v05-m01."""


def solve(odoo):
    # 1. Affecter le paiement à la facture.
    inv = odoo.search_read(
        "account.move", [("partner_id.name", "=", "Distribution Treichville SARL"), ("move_type", "=", "out_invoice")], ["id"]
    )[0]["id"]
    pay = odoo.search_read("account.payment", [("partner_id.name", "=", "Distribution Treichville SARL")], ["id"])[0]["id"]
    line = odoo.search_read(
        "account.move.line",
        [("payment_id", "=", pay), ("account_id.account_type", "=", "asset_receivable")],
        ["id"],
    )[0]["id"]
    odoo.call("account.move", "js_assign_outstanding_line", ids=[inv], line_id=line)

    # 2. TVA sur l'article et sur la facture brouillon.
    tax = odoo.search_read(
        "account.tax", [("type_tax_use", "=", "sale"), ("amount_type", "=", "percent"), ("amount", "=", 18)], ["id"], order="sequence, id", limit=1
    )[0]["id"]
    product = odoo.search_read("product.product", [("default_code", "=", "PEI-20")], ["product_tmpl_id"])[0]
    odoo.call("product.template", "write", ids=[product["product_tmpl_id"][0]], vals={"taxes_id": [(6, 0, [tax])]})
    draft = odoo.search_read(
        "account.move", [("partner_id.name", "=", "Immobilière Plateau SA"), ("move_type", "=", "out_invoice")], ["id"]
    )[0]["id"]
    for l in odoo.search_read("account.move.line", [("move_id", "=", draft), ("display_type", "=", "product")], ["id"]):
        odoo.call("account.move.line", "write", ids=[l["id"]], vals={"tax_ids": [(6, 0, [tax])]})

    # 3. Annuler le doublon fournisseur (le plus récent).
    bills = odoo.search_read(
        "account.move", [("partner_id.name", "=", "Cimenterie de Vridi"), ("ref", "=", "FAC-2026-0412")], ["id"], order="id desc"
    )
    odoo.call("account.move", "button_draft", ids=[bills[0]["id"]])
    odoo.call("account.move", "button_cancel", ids=[bills[0]["id"]])
