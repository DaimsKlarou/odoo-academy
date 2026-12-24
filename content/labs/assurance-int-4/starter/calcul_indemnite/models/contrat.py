from odoo import api, fields, models


class IndemniteContrat(models.Model):
    _name = "indemnite.contrat"
    _description = "Contrat d'assurance"
    _order = "name"

    name = fields.Char("Numéro", required=True)
    assure_id = fields.Many2one("res.partner", "Assuré")
    date_effet = fields.Date("Date d'effet", required=True)
    date_echeance = fields.Date("Échéance", required=True)
    date_resiliation = fields.Date("Date de résiliation")
    valeur_assuree = fields.Float("Valeur assurée")
    prime_annuelle = fields.Float("Prime annuelle")
    prime_payee = fields.Float("Prime payée")
    prime_acquise = fields.Float("Prime acquise", compute="_compute_prorata", store=True)
    prime_a_rembourser = fields.Float("À rembourser", compute="_compute_prorata", store=True)
    sinistre_ids = fields.One2many("indemnite.sinistre", "contrat_id", "Sinistres")

    # Les montants sont enregistrés (store=True) : complétez la liste des champs dont ils dépendent.
    @api.depends("prime_annuelle")
    def _compute_prorata(self):
        """Prime acquise à l'assureur et trop-perçu à rembourser, au jour près."""
        for contrat in self:
            # À écrire. Une date de résiliation peut tomber avant l'effet ou après l'échéance.
            contrat.prime_acquise = 0.0
            contrat.prime_a_rembourser = 0.0
