"""Scénario v01-m02 (Dépôt Forum, Adjamé) : trois anomalies indépendantes injectées dans la base saine.

1. Les commerciaux Koffi et Aya ont reçu « Tous les documents » : chacun voit le portefeuille de l'autre.
2. Le riz est en coût standard (12 000 F) alors qu'il a été acheté à 14 000 F puis 15 000 F.
3. Demi-Gros Abobo dépasse son plafond (3 000 000 F) et une nouvelle commande lui a quand même été confirmée.
"""

from datetime import date, timedelta


def _one(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def _xmlid(odoo, module, name):
    return odoo.search_read("ir.model.data", [("module", "=", module), ("name", "=", name)], ["res_id"], limit=1)[0][
        "res_id"
    ]


def _confirmed_order(odoo, partner, user, lines):
    order = odoo.call(
        "sale.order",
        "create",
        vals_list=[
            {
                "partner_id": partner,
                "user_id": user,
                "order_line": [(0, 0, {"product_id": p, "product_uom_qty": q}) for p, q in lines],
            }
        ],
    )[0]
    odoo.call("sale.order", "action_confirm", ids=[order])
    return order


def seed(odoo):
    koffi = _one(odoo, "res.users", [("login", "=", "k.traore")])
    aya = _one(odoo, "res.users", [("login", "=", "a.yao")])
    abobo = _one(odoo, "res.partner", [("name", "=", "Demi-Gros Abobo")])
    mandjou = _one(odoo, "res.partner", [("name", "=", "Boutique Mandjou")])
    cash = _one(odoo, "res.partner", [("name", "=", "Cash & Carry Yopougon")])
    superette = _one(odoo, "res.partner", [("name", "=", "Supérette Williamsville")])
    rizerie = _one(odoo, "res.partner", [("name", "=", "Rizerie du Sud")])
    huile = _one(odoo, "product.product", [("default_code", "=", "HUI-5")])
    sucre = _one(odoo, "product.product", [("default_code", "=", "SUC-1")])
    riz = _one(odoo, "product.product", [("default_code", "=", "RIZ-25")])

    # 1. Portefeuilles ouverts : les deux commerciaux passent en « Tous les documents ».
    all_leads = _xmlid(odoo, "sales_team", "group_sale_salesman_all_leads")
    odoo.call("res.users", "write", ids=[koffi, aya], vals={"group_ids": [(4, all_leads)]})
    _confirmed_order(odoo, cash, aya, [(huile, 30)])
    _confirmed_order(odoo, superette, aya, [(sucre, 12)])
    _confirmed_order(odoo, mandjou, koffi, [(sucre, 10)])

    # 2. Riz acheté à 14 000 F puis 15 000 F, réceptions validées, catégorie restée en coût standard.
    for qty, price in ((100, 14000), (300, 15000)):
        po = odoo.call(
            "purchase.order",
            "create",
            vals_list=[
                {
                    "partner_id": rizerie,
                    "order_line": [(0, 0, {"product_id": riz, "product_qty": qty, "price_unit": price})],
                }
            ],
        )[0]
        odoo.call("purchase.order", "button_confirm", ids=[po])
        for picking in odoo.search_read("stock.picking", [("purchase_id", "=", po)], ["id"]):
            odoo.call("stock.picking", "button_validate", ids=[picking["id"]])

    # 3. Encours de Demi-Gros Abobo : une facture échue de 2 655 000 F TTC (125 cartons à 18 000 F HT, TVA 18 %),
    #    puis une commande de 849 600 F TTC confirmée malgré le plafond de 3 000 000 F.
    today = date.today()
    invoice = odoo.call(
        "account.move",
        "create",
        vals_list=[
            {
                "move_type": "out_invoice",
                "partner_id": abobo,
                "invoice_user_id": koffi,
                "invoice_date": (today - timedelta(days=60)).isoformat(),
                "invoice_date_due": (today - timedelta(days=30)).isoformat(),
                "invoice_line_ids": [(0, 0, {"product_id": huile, "quantity": 125, "price_unit": 18000})],
            }
        ],
    )[0]
    odoo.call("account.move", "action_post", ids=[invoice])
    _confirmed_order(odoo, abobo, koffi, [(huile, 40)])
