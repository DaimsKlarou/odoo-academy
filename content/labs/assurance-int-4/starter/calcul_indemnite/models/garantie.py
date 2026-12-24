from odoo import fields, models


class IndemniteGarantie(models.Model):
    """Les réglages d'une garantie. Fourni : rien à changer ici."""

    _name = "indemnite.garantie"
    _description = "Garantie"
    _order = "name"

    name = fields.Char("Garantie", required=True)
    taux = fields.Float("Taux de prise en charge (%)", default=100.0)
    franchise = fields.Float("Franchise")
    plafond = fields.Float("Plafond (0 = aucun)")
    regle_proportionnelle = fields.Boolean("Applique la règle proportionnelle")
