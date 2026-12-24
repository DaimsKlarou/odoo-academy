from odoo import fields, models


class PrimeRecu(models.Model):
    _name = "prime.recu"
    _description = "Reçu de prime"
    _order = "date_paiement desc, name desc"

    name = fields.Char("Numéro", required=True)
    echeance_id = fields.Many2one("prime.echeance", "Échéance", required=True, index=True, ondelete="restrict")
    contrat_id = fields.Many2one(related="echeance_id.contrat_id", string="Contrat")
    montant = fields.Float("Montant", required=True)
    reference = fields.Char("Référence de la transaction", required=True)
    moyen = fields.Selection(
        [("especes", "Espèces"), ("cheque", "Chèque"), ("mobile", "Mobile money"), ("carte", "Carte")],
        "Moyen de paiement",
        required=True,
    )
    date_paiement = fields.Date("Payé le", required=True)

    # À écrire : unicité garantie par la base, reçu définitif une fois émis.
