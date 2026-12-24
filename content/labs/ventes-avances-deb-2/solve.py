"""Bonne correction de ventes-avances-deb-2 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def _paiement(odoo, client, montant, sens, journal, memo):
    ids = odoo.call(
        "account.payment",
        "create",
        vals_list=[
            {
                "payment_type": sens,
                "partner_type": "customer",
                "partner_id": client,
                "amount": montant,
                "journal_id": journal,
                "memo": memo,
            }
        ],
    )
    odoo.call("account.payment", "action_post", ids=ids)
    return ids


def _lignes_client(odoo, client):
    return _ids(
        odoo,
        "account.move.line",
        [
            ("partner_id", "=", client),
            ("parent_state", "=", "posted"),
            ("account_id.account_type", "=", "asset_receivable"),
            ("reconciled", "=", False),
        ],
    )


def solve(odoo):
    [caisse] = _ids(odoo, "account.journal", [("code", "=", "CSH1")])
    [banque] = _ids(odoo, "account.journal", [("type", "=", "bank")])
    for sens, code in (("inbound", "521003"), ("outbound", "521004")):
        [compte] = _ids(odoo, "account.account", [("code", "=", code)])
        lignes = _ids(
            odoo, "account.payment.method.line", [("journal_id", "=", caisse), ("payment_type", "=", sens)]
        )
        odoo.call("account.payment.method.line", "write", ids=lignes, vals={"payment_account_id": compte})

    [assi] = _ids(odoo, "res.partner", [("name", "=", "Assi Yapo")])
    _paiement(odoo, assi, 300000, "inbound", caisse, "Avance")
    odoo.call("account.move.line", "reconcile", ids=_lignes_client(odoo, assi))
    _paiement(odoo, assi, 64000, "outbound", caisse, "Reste de l'avance rendu")
    odoo.call("account.move.line", "reconcile", ids=_lignes_client(odoo, assi))

    filaos = _ids(odoo, "sale.order", [("partner_id.name", "=", "Résidence Les Filaos")])
    assistant = odoo.call(
        "sale.advance.payment.inv",
        "create",
        vals_list=[{"advance_payment_method": "percentage", "amount": 30, "sale_order_ids": [[6, 0, filaos]]}],
    )
    odoo.call("sale.advance.payment.inv", "create_invoices", ids=assistant)
    factures = _ids(
        odoo, "account.move", [("partner_id.name", "=", "Résidence Les Filaos"), ("state", "=", "draft")]
    )
    odoo.call("account.move", "action_post", ids=factures)

    [acompte] = odoo.search_read(
        "account.move",
        [("partner_id.name", "=", "Hôtel Ébrié"), ("move_type", "=", "out_invoice")],
        ["journal_id"],
    )
    contexte = {"active_model": "account.move", "active_ids": [acompte["id"]]}
    assistant = odoo.call(
        "account.move.reversal",
        "create",
        vals_list=[{"journal_id": acompte["journal_id"][0], "reason": "Commande abandonnée"}],
        context=contexte,
    )
    odoo.call("account.move.reversal", "refund_moves", ids=assistant, context=contexte)
    avoirs = _ids(odoo, "account.move", [("partner_id.name", "=", "Hôtel Ébrié"), ("move_type", "=", "out_refund")])
    odoo.call("account.move", "action_post", ids=avoirs)
    contexte = {"active_model": "account.move", "active_ids": avoirs}
    assistant = odoo.call(
        "account.payment.register", "create", vals_list=[{"journal_id": banque}], context=contexte
    )
    odoo.call("account.payment.register", "action_create_payments", ids=assistant, context=contexte)
    odoo.call("sale.order", "action_cancel", ids=_ids(odoo, "sale.order", [("partner_id.name", "=", "Hôtel Ébrié")]))
