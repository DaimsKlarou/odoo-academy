"""Bonne correction de assurance-int-3 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _id(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1, order="id")[0]["id"]


def rapprocher(odoo, numero="AU-1104"):
    facture = _id(odoo, "account.move", [("ref", "=", numero), ("move_type", "=", "out_invoice")])
    ligne = _id(
        odoo,
        "account.move.line",
        [
            ("payment_id", "!=", False),
            ("partner_id.name", "=", "Aimé Tanoh"),
            ("account_id.account_type", "=", "asset_receivable"),
        ],
    )
    odoo.call("account.move", "js_assign_outstanding_line", ids=[facture], line_id=ligne)


def appeler(odoo, modele="account.move"):
    if modele == "account.move":
        cible = _id(odoo, modele, [("ref", "=", "AU-1101"), ("move_type", "=", "out_invoice")])
    else:
        cible = _id(odoo, modele, [("name", "=", "Serge Adou")])
    odoo.call(
        modele,
        "activity_schedule",
        ids=[cible],
        act_type_xmlid="mail.mail_activity_data_call",
        date_deadline="2026-12-04",
        summary="Relance de la prime AU-1101",
    )


def suspendre(odoo, numeros=("HA-1102", "HA-1105", "HA-1106")):
    polices = [r["id"] for r in odoo.search_read("x_police", [("x_name", "in", list(numeros))], ["id"])]
    odoo.call("x_police", "write", ids=polices, vals={"x_etat": "suspendue"})


def resilier(odoo, numero="AU-1103"):
    police = _id(odoo, "x_police", [("x_name", "=", numero)])
    odoo.call(
        "x_police",
        "write",
        ids=[police],
        vals={"x_etat": "resiliee", "x_date_resiliation": "2026-11-30", "x_motif_resiliation": "Impayé"},
    )


def fermer_abonnement(odoo, numero="AU-1103"):
    commande = _id(odoo, "sale.order", [("client_order_ref", "=", numero)])
    domaine = [("module", "=", "sale_subscription"), ("name", "=", "close_reason_unpaid_subscription")]
    motif = odoo.search_read("ir.model.data", domaine, ["res_id"])[0]["res_id"]
    contexte = {"active_model": "sale.order", "active_id": commande, "active_ids": [commande]}
    assistant = odoo.call(
        "sale.subscription.close.reason.wizard", "create", vals_list=[{"close_reason_id": motif}], context=contexte
    )
    odoo.call("sale.subscription.close.reason.wizard", "set_close", ids=assistant, context=contexte)


def solve(odoo):
    rapprocher(odoo)
    appeler(odoo)
    suspendre(odoo)
    resilier(odoo)
    fermer_abonnement(odoo)
