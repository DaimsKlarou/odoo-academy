from odoo import fields, models


class PrimeContrat(models.Model):
    _name = "prime.contrat"
    _description = "Contrat à prime récurrente"
    _order = "name"

    name = fields.Char("Numéro", required=True)
    partner_id = fields.Many2one("res.partner", "Souscripteur")
    montant_prime = fields.Float("Prime par échéance", required=True)
    periodicite = fields.Selection(
        [("1", "Mensuelle"), ("3", "Trimestrielle"), ("12", "Annuelle")], "Périodicité", default="1", required=True
    )
    date_debut = fields.Date("Première échéance", required=True)
    date_fin = fields.Date("Fin du contrat")
    etat = fields.Selection(
        [("vigueur", "En vigueur"), ("suspendu", "Suspendu"), ("resilie", "Résilié")],
        "État",
        default="vigueur",
        required=True,
    )
    echeance_ids = fields.One2many("prime.echeance", "contrat_id", "Échéances")

    # À écrire : un changement de « montant_prime » ou de « etat » laisse une ligne dans le journal,
    # avec le nom technique du champ, l'ancienne valeur et la nouvelle.
