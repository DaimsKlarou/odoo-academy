from odoo import fields, models  # noqa: F401  (fields servira à compléter la sélection)


class SaleCommissionPlanAchievement(models.Model):
    _inherit = "sale.commission.plan.achievement"

    # À écrire : ajouter la valeur « amount_collected » (Montant encaissé) au champ de sélection « type ».
    # Pensez à « ondelete » : que deviennent les lignes si le module est désinstallé ?
