"""Bonne correction de compta-int-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _id(odoo, model, domain, order="id"):
    return odoo.search_read(model, domain, ["id"], order=order, limit=1)[0]["id"]


def _compte(odoo, code):
    return _id(odoo, "account.account", [("code", "=", code)])


def solve(odoo):
    # 1. Immobilisation, prorata au 1er juillet 2025.
    ligne = _id(odoo, "account.move.line", [("account_id.code", "=", "244200"), ("move_id.ref", "=", "BB-0725")])
    fiche = odoo.call(
        "account.asset",
        "create",
        vals_list=[
            {
                "name": "Serveur et onduleur",
                "original_move_line_ids": [[6, 0, [ligne]]],
                "acquisition_date": "2025-07-01",
                "method": "linear",
                "method_number": 36,
                "method_period": "1",
                "prorata_computation_type": "constant_periods",
                "prorata_date": "2025-07-01",
                "account_asset_id": _compte(odoo, "244200"),
                "account_depreciation_id": _compte(odoo, "284400"),
                "account_depreciation_expense_id": _compte(odoo, "681300"),
                "journal_id": _id(odoo, "account.journal", [("code", "=", "OD")]),
            }
        ],
    )
    odoo.call("account.asset", "validate", ids=fiche)

    # 2. Cours du jour du virement, puis règlement en dollars.
    odoo.call(
        "res.currency.rate",
        "create",
        vals_list=[
            {
                "currency_id": _id(odoo, "res.currency", [("name", "=", "USD")]),
                "company_id": _id(odoo, "res.company", []),
                "name": "2025-11-20",
                "inverse_company_rate": 615.0,
            }
        ],
    )
    facture = _id(odoo, "account.move", [("ref", "=", "NS-88120")])
    contexte = {"active_model": "account.move", "active_ids": [facture]}
    assistant = odoo.call(
        "account.payment.register", "create", vals_list=[{"payment_date": "2025-11-20"}], context=contexte
    )
    odoo.call("account.payment.register", "action_create_payments", ids=assistant, context=contexte)

    # 3. Avoir sur la facture en double, puis lettrage des deux lignes fournisseur.
    double = odoo.search_read("account.move", [("ref", "=", "ES 1147 bis")], ["journal_id"])[0]
    contexte = {"active_model": "account.move", "active_ids": [double["id"]]}
    assistant = odoo.call(
        "account.move.reversal",
        "create",
        vals_list=[{"reason": "Facture saisie deux fois", "journal_id": double["journal_id"][0], "date": "2025-12-31"}],
        context=contexte,
    )
    odoo.call("account.move.reversal", "refund_moves", ids=assistant, context=contexte)
    avoir = _id(odoo, "account.move", [("reversed_entry_id", "=", double["id"])])
    odoo.call("account.move", "action_post", ids=[avoir])
    lignes = odoo.search_read(
        "account.move.line",
        [
            ("move_id", "in", [double["id"], avoir]),
            ("account_id.account_type", "=", "liability_payable"),
            ("reconciled", "=", False),
        ],
        ["id"],
    )
    if lignes:
        odoo.call("account.move.line", "reconcile", ids=[x["id"] for x in lignes])

    # 4. Fermeture de l'exercice, en dernier.
    verrou = odoo.call("account.change.lock.date", "create", vals_list=[{"fiscalyear_lock_date": "2025-12-31"}])
    odoo.call("account.change.lock.date", "change_lock_date", ids=verrou)
