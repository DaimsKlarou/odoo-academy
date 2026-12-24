"""Bonne correction de abonnements-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def _contrat(odoo, client):
    [ident] = _ids(odoo, "sale.order", [("partner_id.name", "=", client), ("is_subscription", "=", True)])
    return ident


def _facturer(odoo, commande):
    contexte = {"active_model": "sale.order", "active_ids": [commande], "active_id": commande}
    assistant = odoo.call(
        "sale.advance.payment.inv",
        "create",
        vals_list=[{"advance_payment_method": "delivered", "sale_order_ids": [[6, 0, [commande]]]}],
        context=contexte,
    )
    odoo.call("sale.advance.payment.inv", "create_invoices", ids=assistant, context=contexte)
    [ligne] = odoo.search_read("sale.order", [("id", "=", commande)], ["partner_id"])
    factures = _ids(odoo, "account.move", [("partner_id", "=", ligne["partner_id"][0]), ("state", "=", "draft"),
                                           ("move_type", "=", "out_invoice")])  # fmt: skip
    odoo.call("account.move", "action_post", ids=factures)


def _resilier(odoo, client, motif):
    contexte = {"active_model": "sale.order", "active_id": _contrat(odoo, client)}
    assistant = odoo.call(
        "sale.subscription.close.reason.wizard", "create", vals_list=[{"close_reason_id": motif}], context=contexte
    )
    odoo.call("sale.subscription.close.reason.wizard", "set_close", ids=assistant, context=contexte)


def solve(odoo):
    [fibre] = odoo.search_read("product.product", [("name", "=", "Fibre 100 Mb/s")], ["product_tmpl_id"])
    modele = fibre["product_tmpl_id"][0]
    [plan] = odoo.call(
        "sale.subscription.plan",
        "create",
        vals_list=[
            {
                "name": "Trimestriel",
                "billing_period_value": 3,
                "billing_period_unit": "month",
                "auto_close_limit": 30,
                "subscription_rule_ids": [
                    [
                        0,
                        0,
                        {"product_tmpl_id": modele, "compute_price": "fixed", "fixed_price": 115000},
                    ]
                ],
            }
        ],
    )
    [alize] = odoo.call("res.partner", "create", vals_list=[{"name": "Cabinet Dentaire Alizé", "is_company": True}])
    [commande] = odoo.call(
        "sale.order",
        "create",
        vals_list=[
            {
                "partner_id": alize,
                "plan_id": plan,
                "start_date": "2026-12-01",
                "order_line": [[0, 0, {"product_id": fibre["id"], "product_uom_qty": 1}]],
            }
        ],
    )
    odoo.call("sale.order", "action_confirm", ids=[commande])
    _facturer(odoo, commande)

    ecole = _contrat(odoo, "Groupe Scolaire Les Flamboyants")
    odoo.call("sale.order", "prepare_upsell_order", ids=[ecole])
    [vente] = _ids(odoo, "sale.order", [("subscription_id", "=", ecole), ("subscription_state", "=", "7_upsell")])
    [adresse] = _ids(odoo, "product.product", [("name", "=", "Adresse IP fixe")])
    odoo.call(
        "sale.order",
        "write",
        ids=[vente],
        vals={"start_date": "2026-12-01", "order_line": [[0, 0, {"product_id": adresse, "product_uom_qty": 1}]]},
    )
    odoo.call("sale.order", "action_confirm", ids=[vente])
    _facturer(odoo, vente)

    [impaye] = _ids(odoo, "sale.order.close.reason", [("name", "=", "Abonnement impayé")])
    _resilier(odoo, "Restaurant Le Bélier Doré", impaye)
    [depart] = odoo.call("sale.order.close.reason", "create", vals_list=[{"name": "Déménagement hors zone"}])
    _resilier(odoo, "Boutique Perle Rose", depart)

    [facture] = odoo.search_read(
        "account.move",
        [("partner_id.name", "=", "Boutique Perle Rose"), ("invoice_date", "=", "2026-12-01")],
        ["journal_id"],
    )
    contexte = {"active_model": "account.move", "active_ids": [facture["id"]]}
    assistant = odoo.call(
        "account.move.reversal",
        "create",
        vals_list=[{"journal_id": facture["journal_id"][0], "reason": "Service arrêté le 30 novembre"}],
        context=contexte,
    )
    odoo.call("account.move.reversal", "refund_moves", ids=assistant, context=contexte)
    avoirs = _ids(
        odoo, "account.move", [("partner_id.name", "=", "Boutique Perle Rose"), ("move_type", "=", "out_refund")]
    )
    odoo.call("account.move", "action_post", ids=avoirs)
    odoo.call("sale.order", "reopen_order", ids=[_contrat(odoo, "Studio Photo Horizon")])
