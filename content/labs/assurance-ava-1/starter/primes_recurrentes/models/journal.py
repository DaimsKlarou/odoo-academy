from odoo import fields, models


class PrimeJournal(models.Model):
    """Journal d'audit : ce qui s'est passé, quand, et par qui."""

    _name = "prime.journal"
    _description = "Journal d'audit des primes"
    _order = "id desc"

    contrat_id = fields.Many2one("prime.contrat", "Contrat", index=True, ondelete="cascade")
    operation = fields.Selection(
        [
            ("echeance", "Échéance créée"),
            ("encaissement", "Encaissement"),
            ("refus", "Paiement refusé"),
            ("modification", "Contrat modifié"),
        ],
        "Opération",
        required=True,
    )
    detail = fields.Char("Détail")
    champ = fields.Char("Champ modifié")
    ancienne_valeur = fields.Char("Ancienne valeur")
    nouvelle_valeur = fields.Char("Nouvelle valeur")
    auteur_id = fields.Many2one("res.users", "Auteur", required=True)
    date_heure = fields.Datetime("Date et heure", required=True, default=fields.Datetime.now)

    # À écrire : une ligne de journal ne se modifie pas et ne se supprime pas, même par l'administrateur.
