from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError


class PrimeEcheance(models.Model):
    _name = "prime.echeance"
    _description = "Échéance de prime"
    _order = "date_echeance, id"
    _rec_name = "date_echeance"

    contrat_id = fields.Many2one("prime.contrat", "Contrat", required=True, index=True, ondelete="restrict")
    date_echeance = fields.Date("Due le", required=True)
    montant = fields.Float("Montant", required=True)
    etat = fields.Selection([("due", "À payer"), ("payee", "Payée")], "État", default="due", required=True)
    recu_ids = fields.One2many("prime.recu", "echeance_id", "Reçu")

    @api.model
    def _cron_generer(self):
        self.generer(fields.Date.today())

    @api.model
    def generer(self, date_limite):
        """Crée les échéances dues jusqu'à `date_limite` comprise (une date, ou un texte « 2027-03-31 »)."""
        date_limite = fields.Date.to_date(date_limite)
        for contrat in self.env["prime.contrat"].search([]):
            date = contrat.date_debut
            while date <= date_limite:
                self.create({"contrat_id": contrat.id, "date_echeance": date, "montant": contrat.montant_prime})
                date += relativedelta(months=int(contrat.periodicite))
        return True

    def encaisser(self, montant, reference, moyen, date_paiement):
        """Appelée par la plateforme et par le guichet, pour une seule échéance.

        Rend {"accepte": bool, "recu": id du reçu ou False, "motif": texte ou False}.
        """
        self.ensure_one()
        if self.etat == "payee":
            raise UserError("Cette échéance est déjà payée.")
        if montant != self.montant:
            raise UserError("Le montant reçu n'est pas celui de l'échéance.")
        date_paiement = fields.Date.to_date(date_paiement)
        nombre = self.env["prime.recu"].search_count([])
        recu = self.env["prime.recu"].create(
            {
                "name": f"REC/{date_paiement.year}/{nombre + 1:05d}",
                "echeance_id": self.id,
                "montant": montant,
                "reference": reference,
                "moyen": moyen,
                "date_paiement": date_paiement,
            }
        )
        self.etat = "payee"
        return {"accepte": True, "recu": recu.id, "motif": False}
