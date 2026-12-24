"""Bonne correction de ventes-avances-int-2 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

`FILES` : fichiers que l'apprenant écrit dans l'espace de code (chemin → contenu).
"""

PLAN = """\
from odoo import fields, models


class SaleCommissionPlanAchievement(models.Model):
    _inherit = "sale.commission.plan.achievement"

    type = fields.Selection(
        selection_add=[("amount_collected", "Montant encaissé")],
        ondelete={"amount_collected": "cascade"},
    )
"""

RAPPORT = '''\
from odoo import models


class SaleCommissionAchievementReport(models.Model):
    _inherit = "sale.commission.achievement.report"

    def _commission_lines_cte(self, users=None, teams=None):
        return super()._commission_lines_cte(users, teams) + [self._encaissements(users, teams)]

    def _encaissements(self, users=None, teams=None):
        """Paiements lettrés avec une facture client, hors taxes, à la date du paiement."""
        filtre = ""
        if users:
            filtre += " AND scpu.user_id IN (%s)" % ",".join(str(int(i)) for i in users.ids)
        if teams:
            filtre += " AND inv.team_id IN (%s)" % ",".join(str(int(i)) for i in teams.ids)
        return (
            f"""
encaissements AS (
    SELECT
        row_number() OVER (ORDER BY apr.id, scpa.id, scpu.id) * 10 + 5 AS id,
        scpu.user_id,
        inv.team_id,
        scp.id AS plan_id,
        (scpa.rate * apr.amount * inv.amount_untaxed_signed
            / NULLIF(inv.amount_total_signed, 0))::double precision AS achieved,
        company.currency_id,
        pay.date,
        scp.company_id AS plan_company_id,
        inv.company_id AS achievement_company_id,
        inv.id AS related_res_id,
        inv.partner_id,
        'account.move'::text AS related_res_model
    FROM account_partial_reconcile apr
    JOIN account_move_line debit ON debit.id = apr.debit_move_id
    JOIN account_move inv ON inv.id = debit.move_id
    JOIN account_move_line credit ON credit.id = apr.credit_move_id
    JOIN account_move pay ON pay.id = credit.move_id
    JOIN res_company company ON company.id = inv.company_id
    JOIN sale_commission_plan_user scpu ON TRUE
    JOIN sale_commission_plan scp ON scp.id = scpu.plan_id
    JOIN sale_commission_plan_achievement scpa ON scpa.plan_id = scp.id
    WHERE scp.active
      AND scp.state = 'approved'
      AND scpa.type = 'amount_collected'
      AND inv.move_type = 'out_invoice'
      AND inv.state = 'posted'
      AND pay.origin_payment_id IS NOT NULL
      AND CASE WHEN scp.user_type = 'team'
               THEN inv.team_id = scp.team_id
               ELSE inv.invoice_user_id = scpu.user_id END
      AND pay.date BETWEEN COALESCE(scpu.date_from, scp.date_from) AND COALESCE(scpu.date_to, scp.date_to)
      {filtre}
)""",
            "encaissements",
        )
'''

FILES = {
    "commission_encaissement/models/plan.py": PLAN,
    "commission_encaissement/models/rapport.py": RAPPORT,
}
