"""Scénario v10-m01 : dossier de reprise. Six désordres (stock, taxe, prix fournisseur, paiement non lettré,
date de verrouillage, droits) et des éléments normaux qui ne doivent pas être touchés."""

import datetime

PWD = "Academy-Test-2026!"


def _xmlid(odoo, module, name):
    return odoo.search_read("ir.model.data", [("module", "=", module), ("name", "=", name)], ["res_id"], limit=1)[0]["res_id"]


def _partner(odoo, name):
    return odoo.search_read("res.partner", [("name", "=", name)], ["id"], limit=1)[0]["id"]


def _product(odoo, code):
    return odoo.search_read("product.product", [("default_code", "=", code)], ["id", "product_tmpl_id"], limit=1)[0]


def seed(odoo):
    ciment = _product(odoo, "CIM-50")
    fer = _product(odoo, "FER-10")
    tva = odoo.search_read("account.tax", [("type_tax_use", "=", "sale"), ("amount", "=", 18)], ["id"], limit=1)[0]["id"]

    # 1. Briques : article non stockable (suivi de stock décoché). 2. Carrelage : aucune taxe de vente.
    # Produit archivé volontairement (fausse piste).
    odoo.call(
        "product.product",
        "create",
        vals_list=[
            {"name": "Brique creuse 15 cm (palette)", "default_code": "BRI-15", "type": "consu", "is_storable": False,
             "list_price": 85000, "standard_price": 60000},
            {"name": "Carrelage grès cérame 60x60 (m²)", "default_code": "CAR-60", "type": "consu", "is_storable": True,
             "list_price": 12500, "standard_price": 9000, "taxes_id": [(6, 0, [])]},
            {"name": "Ciment CPJ 35 (sac de 50 kg, arrêté)", "default_code": "CIM-35", "type": "consu", "is_storable": True,
             "list_price": 5800, "standard_price": 4500, "active": False},
        ],
    )

    # 3. Achats : dernier bon de commande confirmé à 4 800 F, mais ligne de prix fournisseur à 480 F.
    vendor = _partner(odoo, "Cimenterie de Vridi")
    po = odoo.call(
        "purchase.order",
        "create",
        vals_list=[{"partner_id": vendor, "order_line": [(0, 0, {"product_id": ciment["id"], "product_qty": 200, "price_unit": 4800})]}],
    )[0]
    odoo.call("purchase.order", "button_confirm", ids=[po])
    odoo.call(
        "product.supplierinfo",
        "create",
        vals_list=[{"partner_id": vendor, "product_tmpl_id": ciment["product_tmpl_id"][0], "price": 480, "min_qty": 1}],
    )

    # 4. Compta : facture client validée et paiement comptabilisé mais jamais lettré.
    customer = _partner(odoo, "Quincaillerie Adjamé")
    inv = odoo.call(
        "account.move",
        "create",
        vals_list=[{"move_type": "out_invoice", "partner_id": customer,
                    "invoice_line_ids": [(0, 0, {"product_id": fer["id"], "quantity": 100, "price_unit": 4200})]}],
    )[0]
    odoo.call("account.move", "action_post", ids=[inv])
    total = odoo.search_read("account.move", [("id", "=", inv)], ["amount_total"])[0]["amount_total"]
    bank = odoo.search_read("account.journal", [("type", "=", "bank")], ["id"], limit=1)[0]["id"]
    pay = odoo.call(
        "account.payment",
        "create",
        vals_list=[{"payment_type": "inbound", "partner_type": "customer", "partner_id": customer, "amount": total, "journal_id": bank}],
    )[0]
    odoo.call("account.payment", "action_post", ids=[pay])

    # Fausse piste : facture fournisseur en brouillon (en attente de réception).
    odoo.call(
        "account.move",
        "create",
        vals_list=[{"move_type": "in_invoice", "partner_id": _partner(odoo, "Ferronnerie du Plateau"),
                    "invoice_date": datetime.date.today().isoformat(),
                    "invoice_line_ids": [(0, 0, {"product_id": fer["id"], "quantity": 50, "price_unit": 3300})]}],
    )

    # 6. Droits : commerciale sans groupe Ventes.
    odoo.call(
        "res.users",
        "create",
        vals_list=[{"name": "Mariam Ouattara", "login": "m.ouattara@treichville.test", "password": PWD,
                    "group_ids": [(6, 0, [_xmlid(odoo, "base", "group_user")])]}],
    )

    # 5. Verrouillage des ventes daté dans le futur (en dernier, pour ne pas fausser le reste du seed).
    company = odoo.search_read("res.company", [], ["id"], limit=1)[0]["id"]
    future = (datetime.date.today() + datetime.timedelta(days=75)).isoformat()
    odoo.call("res.company", "write", ids=[company], vals={"sale_lock_date": future})
