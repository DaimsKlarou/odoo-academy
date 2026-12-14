from odoo import fields, models


class Paiement(models.Model):
    _name = "academy.paiement"
    _description = "Paiement reçu par webhook"
    _order = "id desc"

    reference = fields.Char(required=True, index=True)
    montant = fields.Float(required=True)
    recu_le = fields.Datetime("Reçu le", default=fields.Datetime.now)
