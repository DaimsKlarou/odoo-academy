from odoo import fields, models


class IndemniteSinistre(models.Model):
    _name = "indemnite.sinistre"
    _description = "Sinistre"
    _order = "date_survenance desc, id desc"

    name = fields.Char("Numéro", required=True)
    contrat_id = fields.Many2one("indemnite.contrat", "Contrat", required=True, index=True, ondelete="restrict")
    garantie_id = fields.Many2one("indemnite.garantie", "Garantie", required=True, ondelete="restrict")
    date_survenance = fields.Date("Survenu le", required=True)
    montant_dommage = fields.Float("Montant du dommage")
    valeur_reelle = fields.Float("Valeur réelle du bien (0 = non expertisée)")
    # Chaque étape est gardée : le gestionnaire doit pouvoir expliquer le montant au client.
    apres_proportionnelle = fields.Float("1. Après règle proportionnelle", readonly=True)
    apres_taux = fields.Float("2. Après taux", readonly=True)
    apres_franchise = fields.Float("3. Après franchise", readonly=True)
    indemnite = fields.Float("4. Indemnité", readonly=True)
    motif = fields.Char("Motif si non couvert", readonly=True)
    etat = fields.Selection(
        [("brouillon", "À calculer"), ("valide", "Validé")], "État", default="brouillon", required=True, readonly=True
    )

    def action_calculer(self):
        """Remplit les quatre étapes et le motif, dans l'ordre du ticket.

        `indemnite` est le montant final : après plafond et arrondi au franc.
        """
        for sinistre in self:
            # À écrire. Les réglages sont sur sinistre.garantie_id, les dates sur sinistre.contrat_id.
            sinistre.write(
                {
                    "apres_proportionnelle": 0.0,
                    "apres_taux": 0.0,
                    "apres_franchise": 0.0,
                    "indemnite": 0.0,
                    "motif": False,
                }
            )
        return True

    def action_valider(self):
        """Calcule puis valide, un dossier après l'autre. Fourni : rien à changer ici."""
        for sinistre in self:
            sinistre.action_calculer()
            sinistre.etat = "valide"
        return True
