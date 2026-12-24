"""Bonne correction de donnees-deb-2 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _action(odoo, xmlid):
    module, nom = xmlid.split(".")
    [row] = odoo.search_read("ir.model.data", [("module", "=", module), ("name", "=", nom)], ["res_id"])
    return row["res_id"]


def solve(odoo):
    # Même forme que les favoris enregistrés depuis la barre de recherche : liste, tableau croisé et graphique.
    favoris = [
        (
            "Q1 - Commandes de novembre 2026 par client",
            "sale.report",
            "sale.action_order_report_all",
            "['&', ('state', 'not in', ('draft', 'cancel', 'sent')), "
            "'&', ('date', '>=', '2026-11-01 00:00:00'), ('date', '<=', '2026-11-30 23:59:59')]",
            {"group_by": ["partner_id"]},
        ),
        (
            "Q2 - Ventes par famille et par mois",
            "sale.report",
            "sale.action_order_report_all",
            "['&', ('state', '=', 'sale'), "
            "'&', ('date', '>=', '2026-09-01 00:00:00'), ('date', '<=', '2026-11-30 23:59:59')]",
            {
                "group_by": [],
                "pivot_measures": ["price_subtotal"],
                "pivot_row_groupby": ["categ_id"],
                "pivot_column_groupby": ["date:month"],
            },
        ),
        (
            "Q3 - Factures échues au 30/11/2026",
            "account.move",
            "account.action_move_out_invoice",
            "['&', '&', '&', ('state', '=', 'posted'), ('move_type', '=', 'out_invoice'), "
            "('payment_state', 'in', ('not_paid', 'partial')), ('invoice_date_due', '<=', '2026-11-30')]",
            {"group_by": ["partner_id"]},
        ),
        (
            "Q4 - Devis d'octobre 2026 sans réponse",
            "sale.order",
            "sale.action_quotations_with_onboarding",
            "['&', ('state', '=', 'sent'), "
            "'&', ('date_order', '>=', '2026-10-01 00:00:00'), ('date_order', '<=', '2026-10-31 23:59:59')]",
            {"group_by": ["user_id"]},
        ),
        (
            "Q5 - Achats confirmés en novembre 2026",
            "purchase.report",
            "purchase.action_purchase_order_report_all",
            "['&', '&', '&', ('state', '!=', 'draft'), ('state', '!=', 'sent'), ('state', '!=', 'cancel'), "
            "'&', ('date_approve', '>=', '2026-11-01 00:00:00'), ('date_approve', '<=', '2026-11-30 23:59:59')]",
            {"group_by": [], "graph_groupbys": ["partner_id"], "graph_measure": "untaxed_total"},
        ),
    ]
    for nom, modele, action, domaine, contexte in favoris:
        odoo.call(
            "ir.filters",
            "create_filter",
            vals={
                "name": nom,
                "model_id": modele,
                "action_id": _action(odoo, action),
                "domain": domaine,
                "context": str(contexte),
                "user_ids": [],
            },
        )
    [directeur] = odoo.search_read("res.partner", [("name", "=", "Olivier Séry")], ["id"])
    odoo.call(
        "res.partner",
        "message_post",
        ids=[directeur["id"]],
        body=(
            "Q1 : Supérette Belle Vue, 2 206 500 FCFA. Q2 : Jus, 15 675 000 FCFA. Q3 : 1 621 600 FCFA. "
            "Q4 : 7 devis, 4 690 800 FCFA. Q5 : 18 418 080 FCFA."
        ),
        message_type="comment",
        subtype_xmlid="mail.mt_note",
    )
