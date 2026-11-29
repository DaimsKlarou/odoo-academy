"""Bonne correction de v10-m01."""

NOGC = {"context": {"active_test": False}}


def solve(odoo):
    # 5. Lever d'abord le verrouillage dans le futur.
    company = odoo.search_read("res.company", [], ["id"], limit=1)[0]["id"]
    odoo.call("res.company", "write", ids=[company], vals={"sale_lock_date": False})
    # 1. Briques : suivre le stock.
    brique = odoo.search_read("product.product", [("default_code", "=", "BRI-15")], ["id"])[0]["id"]
    odoo.call("product.product", "write", ids=[brique], vals={"is_storable": True})
    # 2. Carrelage : TVA 18 %.
    tva = odoo.search_read("account.tax", [("type_tax_use", "=", "sale"), ("amount", "=", 18)], ["id"], limit=1)[0]["id"]
    carrelage = odoo.search_read("product.product", [("default_code", "=", "CAR-60")], ["id"])[0]["id"]
    odoo.call("product.product", "write", ids=[carrelage], vals={"taxes_id": [(6, 0, [tva])]})
    # 3. Prix fournisseur du ciment.
    infos = odoo.search_read("product.supplierinfo", [("partner_id.name", "=", "Cimenterie de Vridi")], ["id"], **NOGC)
    odoo.call("product.supplierinfo", "write", ids=[i["id"] for i in infos], vals={"price": 4800})
    # 4. Rapprocher le paiement de la facture.
    inv = odoo.search_read("account.move", [("partner_id.name", "=", "Quincaillerie Adjamé"), ("move_type", "=", "out_invoice")], ["id"])[0]["id"]
    pay = odoo.search_read("account.payment", [("partner_id.name", "=", "Quincaillerie Adjamé")], ["move_id"])[0]["move_id"][0]
    line = odoo.search_read(
        "account.move.line", [("move_id", "=", pay), ("account_id.account_type", "=", "asset_receivable")], ["id"]
    )[0]["id"]
    odoo.call("account.move", "js_assign_outstanding_line", ids=[inv], line_id=line)
    # 6. Droits de la commerciale : Ventes / Utilisateur.
    user = odoo.search_read("res.users", [("login", "=", "m.ouattara@treichville.test")], ["id"])[0]["id"]
    grp = odoo.search_read("ir.model.data", [("module", "=", "sales_team"), ("name", "=", "group_sale_salesman")], ["res_id"])[0]["res_id"]
    odoo.call("res.users", "write", ids=[user], vals={"group_ids": [(4, grp)]})
