"""Bonne correction d'assurance-int-2 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _un(odoo, modele, domaine):
    return odoo.search_read(modele, domaine, ["id"], limit=1)[0]["id"]


def _avoir(odoo, jour):
    """Bouton « Avoir » de la facture du jour donné, puis comptabilisation de l'avoir."""
    facture = _un(odoo, "account.move", [("invoice_date", "=", jour), ("move_type", "=", "out_invoice")])
    contexte = {"active_model": "account.move", "active_ids": [facture]}
    journal = _un(odoo, "account.journal", [("type", "=", "sale")])
    valeurs = {"journal_id": journal, "date": "2026-12-04", "reason": "Prime postérieure à la fin du contrat"}
    assistant = odoo.call("account.move.reversal", "create", vals_list=[valeurs], context=contexte)
    odoo.call("account.move.reversal", "refund_moves", ids=assistant, context=contexte)
    avoir = _un(odoo, "account.move", [("reversed_entry_id", "=", facture)])
    odoo.call("account.move", "action_post", ids=[avoir])
    return facture, avoir


def solve(odoo):
    banque = _un(odoo, "account.journal", [("type", "=", "bank")])
    sinistre = _un(odoo, "x_sinistre", [("x_name", "=", "SIN-2026-0340")])
    garantie = _un(odoo, "x_garantie", [("x_name", "=", "Capital décès")])

    for nom in ("Rose Ettien", "Luc Ettien"):
        paiement = odoo.call(
            "account.payment",
            "create",
            vals_list=[
                {
                    "payment_type": "outbound",
                    "partner_type": "supplier",
                    "partner_id": _un(odoo, "res.partner", [("name", "=", nom)]),
                    "amount": 5_000_000,
                    "date": "2026-12-04",
                    "journal_id": banque,
                    "memo": "SIN-2026-0340, capital de la police VIE-2024-0118",
                }
            ],
        )
        odoo.call("account.payment", "action_post", ids=paiement)

    police = _un(odoo, "x_police", [("x_name", "=", "VIE-2024-0118")])
    odoo.call(
        "x_police",
        "write",
        ids=[police],
        vals={"x_etat": "resiliee", "x_date_resiliation": "2026-10-12", "x_motif_resiliation": "Décès de l'assuré"},
    )
    abonnement = _un(odoo, "sale.order", [("client_order_ref", "=", "VIE-2024-0118")])
    [motif] = odoo.search_read(
        "ir.model.data", [("module", "=", "sale_subscription"), ("name", "=", "close_reason_5")], ["res_id"]
    )
    contexte = {"active_id": abonnement}
    assistant = odoo.call(
        "sale.subscription.close.reason.wizard",
        "create",
        vals_list=[{"close_reason_id": motif["res_id"]}],
        context=contexte,
    )
    odoo.call("sale.subscription.close.reason.wizard", "set_close", ids=assistant, context=contexte)

    _facture, avoir = _avoir(odoo, "2026-11-01")  # prime encaissée : avoir, puis remboursement
    contexte = {"active_model": "account.move", "active_ids": [avoir]}
    valeurs = {"payment_date": "2026-12-04", "journal_id": banque}
    assistant = odoo.call("account.payment.register", "create", vals_list=[valeurs], context=contexte)
    odoo.call("account.payment.register", "action_create_payments", ids=assistant, context=contexte)

    facture, avoir = _avoir(odoo, "2026-12-01")  # prime impayée : l'avoir solde la facture
    lignes = odoo.search_read(
        "account.move.line",
        [
            ("move_id", "in", [facture, avoir]),
            ("account_id.account_type", "=", "asset_receivable"),
            ("reconciled", "=", False),
        ],
        ["id"],
    )
    if lignes:
        odoo.call("account.move.line", "reconcile", ids=[x["id"] for x in lignes])

    odoo.call(
        "x_sinistre",
        "write",
        ids=[sinistre],
        vals={
            "x_garantie_id": garantie,
            "x_indemnite": 10_000_000,
            "x_date_complet": "2026-11-26",
            "x_date_reglement": "2026-12-04",
            "x_etat": "clos",
        },
    )
    odoo.call(
        "x_sinistre",
        "message_post",
        ids=[sinistre],
        message_type="comment",
        body="Versé le 04/12/2026 : 5 000 000 FCFA à Mme Rose Ettien et 5 000 000 FCFA à M. Luc Ettien. Primes de "
        "novembre et décembre annulées par avoir ; novembre, 25 000 FCFA, remboursé sur le compte de M. Paul Ettien.",
    )
