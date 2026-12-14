from odoo import fields, models  # noqa: F401  (fields servira à déclarer le champ)


class ResPartner(models.Model):
    _inherit = "res.partner"

    # À écrire : le champ qui liste les visites d'un client (lien inverse vers academy.visite).
