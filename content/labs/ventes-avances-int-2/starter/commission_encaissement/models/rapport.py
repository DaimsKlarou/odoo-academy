from odoo import models


class SaleCommissionAchievementReport(models.Model):
    _inherit = "sale.commission.achievement.report"

    def _commission_lines_cte(self, users=None, teams=None):
        # Chaque élément de la liste est un couple (SQL d'un bloc « nom AS (...) », nom du bloc).
        # À compléter : ajouter votre bloc à ceux d'Odoo, sans les remplacer.
        return super()._commission_lines_cte(users, teams)

    def _encaissements(self, users=None, teams=None):
        """Bloc SQL des montants encaissés.

        Colonnes attendues, dans CET ordre (les blocs sont assemblés par UNION ALL) :
        id, user_id, team_id, plan_id, achieved, currency_id, date, plan_company_id, achievement_company_id,
        related_res_id, partner_id, related_res_model

        Tables utiles :
        - account_partial_reconcile : debit_move_id et credit_move_id (des lignes), amount (le montant lettré) ;
        - account_move_line, puis account_move : la facture d'un côté, la pièce qui la règle de l'autre ;
        - account_move.origin_payment_id : rempli seulement si la pièce vient d'un paiement ;
        - account_move.amount_untaxed_signed et amount_total_signed : pour le prorata hors taxes ;
        - sale_commission_plan, sale_commission_plan_achievement (type, rate), sale_commission_plan_user.
        """
        # À écrire.
