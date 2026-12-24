"""Bonne correction de achats-deb-2 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def solve(odoo):
    [sacherie] = _ids(odoo, "res.partner", [("name", "=", "Sacherie du Comoé")])
    [sac] = _ids(odoo, "product.product", [("name", "ilike", "Sac de jute")])
    [banque] = _ids(odoo, "account.journal", [("type", "=", "bank")])

    accord = odoo.call(
        "purchase.requisition",
        "create",
        vals_list=[
            {
                "vendor_id": sacherie,
                "requisition_type": "blanket_order",
                "date_start": "2026-10-01",
                "date_end": "2027-03-31",
                "line_ids": [[0, 0, {"product_id": sac, "product_qty": 20000, "price_unit": 850}]],
            }
        ],
    )
    odoo.call("purchase.requisition", "action_confirm", ids=accord)

    # Le prix n'est pas saisi : il doit venir de l'accord.
    commande = odoo.call(
        "purchase.order",
        "create",
        vals_list=[
            {
                "partner_id": sacherie,
                "requisition_id": accord[0],
                "order_line": [[0, 0, {"product_id": sac, "product_qty": 4000}]],
            }
        ],
    )
    odoo.call("purchase.order", "button_confirm", ids=commande)

    acompte = odoo.call(
        "account.payment",
        "create",
        vals_list=[
            {
                "payment_type": "outbound",
                "partner_type": "supplier",
                "partner_id": sacherie,
                "amount": 1000000,
                "date": "2026-12-02",
                "journal_id": banque,
                "memo": "Acompte sacs de jute",
            }
        ],
    )
    odoo.call("account.payment", "action_post", ids=acompte)

    odoo.call("purchase.order", "action_create_invoice", ids=commande)
    facture = _ids(odoo, "account.move", [("move_type", "=", "in_invoice"), ("state", "=", "draft")])
    odoo.call("account.move", "write", ids=facture, vals={"ref": "SC-2026-118", "invoice_date": "2026-12-10"})
    odoo.call("account.move", "action_post", ids=facture)

    [piece] = odoo.search_read("account.move", [("id", "in", facture)], ["journal_id"])
    contexte = {"active_model": "account.move", "active_ids": facture}
    assistant = odoo.call(
        "account.move.reversal",
        "create",
        vals_list=[{"journal_id": piece["journal_id"][0], "date": "2026-12-14", "reason": "200 sacs déchirés"}],
        context=contexte,
    )
    odoo.call("account.move.reversal", "refund_moves", ids=assistant, context=contexte)
    avoir = _ids(odoo, "account.move", [("move_type", "=", "in_refund"), ("state", "=", "draft")])
    [ligne] = _ids(odoo, "account.move.line", [("move_id", "in", avoir), ("product_id", "=", sac)])
    odoo.call(
        "account.move",
        "write",
        ids=avoir,
        vals={
            "ref": "AV-2026-031",
            "invoice_date": "2026-12-14",
            "invoice_line_ids": [[1, ligne, {"quantity": 200}]],
        },
    )
    odoo.call("account.move", "action_post", ids=avoir)

    [paiement] = odoo.search_read("account.payment", [("id", "in", acompte)], ["move_id"])
    lignes = _ids(
        odoo,
        "account.move.line",
        [
            ("move_id", "in", [*facture, *avoir, paiement["move_id"][0]]),
            ("account_id.account_type", "=", "liability_payable"),
            ("reconciled", "=", False),
        ],
    )
    odoo.call("account.move.line", "reconcile", ids=lignes)
