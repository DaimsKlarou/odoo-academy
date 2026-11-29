"""Scénario v05-m01 : paiement non rapproché, article sans TVA (facture brouillon sans taxe), facture fournisseur en double."""

REF = "FAC-2026-0412"


def _one(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def _tax(odoo, use):
    taxes = odoo.search_read(
        "account.tax",
        [("type_tax_use", "=", use), ("amount_type", "=", "percent"), ("amount", "=", 18)],
        ["id"],
        order="sequence, id",
        limit=1,
    )
    return taxes[0]["id"]


def seed(odoo):
    sale_tax = _tax(odoo, "sale")
    purchase_tax = _tax(odoo, "purchase")
    bank = _one(odoo, "account.journal", [("type", "=", "bank")])

    # Anomalie 1 : facture client comptabilisée, paiement reçu mais jamais rapproché.
    client = odoo.call(
        "res.partner", "create", vals_list=[{"name": "Distribution Treichville SARL", "is_company": True, "city": "Abidjan"}]
    )[0]
    invoice = odoo.call(
        "account.move",
        "create",
        vals_list=[
            {
                "move_type": "out_invoice",
                "partner_id": client,
                "invoice_line_ids": [
                    (0, 0, {"name": "Fourniture de fer à béton", "quantity": 1, "price_unit": 200000, "tax_ids": [(6, 0, [sale_tax])]})
                ],
            }
        ],
    )[0]
    odoo.call("account.move", "action_post", ids=[invoice])
    payment = odoo.call(
        "account.payment",
        "create",
        vals_list=[
            {
                "payment_type": "inbound",
                "partner_type": "customer",
                "partner_id": client,
                "amount": 236000,
                "journal_id": bank,
                "memo": "Virement client",
            }
        ],
    )[0]
    odoo.call("account.payment", "action_post", ids=[payment])

    # Anomalie 2 : article sans taxe de vente, facture en brouillon sans TVA.
    promoteur = odoo.call(
        "res.partner", "create", vals_list=[{"name": "Immobilière Plateau SA", "is_company": True, "city": "Abidjan"}]
    )[0]
    peinture = odoo.call(
        "product.product",
        "create",
        vals_list=[
            {
                "name": "Peinture façade 20 L (seau)",
                "default_code": "PEI-20",
                "type": "consu",
                "list_price": 25000,
                "taxes_id": [(6, 0, [])],
            }
        ],
    )[0]
    odoo.call(
        "account.move",
        "create",
        vals_list=[
            {
                "move_type": "out_invoice",
                "partner_id": promoteur,
                "invoice_line_ids": [(0, 0, {"product_id": peinture, "quantity": 20, "price_unit": 25000, "tax_ids": [(6, 0, [])]})],
            }
        ],
    )

    # Anomalie 3 : même facture fournisseur saisie et comptabilisée deux fois.
    supplier = _one(odoo, "res.partner", [("name", "=", "Cimenterie de Vridi")])
    for _ in range(2):
        bill = odoo.call(
            "account.move",
            "create",
            vals_list=[
                {
                    "move_type": "in_invoice",
                    "partner_id": supplier,
                    "ref": REF,
                    "invoice_date": "2026-11-05",
                    "invoice_line_ids": [
                        (0, 0, {"name": "Livraison de ciment CPJ 45", "quantity": 1, "price_unit": 450000, "tax_ids": [(6, 0, [purchase_tax])]})
                    ],
                }
            ],
        )[0]
        odoo.call("account.move", "action_post", ids=[bill])
