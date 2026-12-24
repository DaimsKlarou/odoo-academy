from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class PhotoMesure(models.Model):
    _name = "photo.mesure"
    _description = "Photo datée d'une mesure"
    _order = "date_photo desc, company_id, mesure"

    date_photo = fields.Date("Date de la photo", required=True, index=True)
    company_id = fields.Many2one("res.company", "Société", required=True, index=True)
    mesure = fields.Selection([("creances", "Créances clients"), ("stock", "Stock")], "Mesure", required=True)
    currency_id = fields.Many2one(related="company_id.currency_id", string="Monnaie de la société")
    montant = fields.Monetary("Montant mesuré")
    solde_comptable = fields.Monetary("Solde comptable")
    ecart = fields.Monetary("Écart", compute="_compute_ecart", store=True)
    devise_groupe_id = fields.Many2one(
        "res.currency", "Monnaie du groupe", required=True, default=lambda self: self.env.ref("base.XOF")
    )
    montant_groupe = fields.Monetary("Montant en FCFA", currency_field="devise_groupe_id")
    figee = fields.Boolean("Figée", help="Une photo figée a été présentée au conseil : elle ne change plus.")
    calcule_le = fields.Datetime("Calculée le", readonly=True)

    @api.depends("montant", "solde_comptable")
    def _compute_ecart(self):
        for photo in self:
            photo.ecart = photo.montant - photo.solde_comptable

    @api.model
    def _cron_fin_de_mois(self):
        """Appelée par l'action planifiée, avec le compte technique d'Odoo."""
        self.prendre_photos(fields.Date.today() + relativedelta(day=1, days=-1))

    @api.model
    def prendre_photos(self, date_photo):
        """Photographie chaque mesure de chaque société à `date_photo` (date ou texte « 2026-11-30 »).

        Première version de votre collègue : une seule société, toujours une nouvelle ligne.
        """
        jour = fields.Date.to_date(date_photo)
        societe = self.env.company
        for mesure in ("creances", "stock"):
            montant = self._mesurer(societe, mesure, jour)
            self.create(
                {
                    "date_photo": jour,
                    "company_id": societe.id,
                    "mesure": mesure,
                    "montant": montant,
                    "solde_comptable": self._solde_comptable(societe, mesure, jour),
                    "montant_groupe": montant,
                    "calcule_le": fields.Datetime.now(),
                }
            )
        return True

    def _mesurer(self, societe, mesure, jour):
        """Valeur de la mesure à la date, dans la monnaie de la société.

        Première version : les chiffres d'aujourd'hui, quelle que soit la date demandée.

        Pistes : account.partial.reconcile porte les lettrages (amount, max_date, debit_move_id, credit_move_id) ; un
        article sait donner sa valeur totale (total_value) à une date avec `to_date` dans le contexte, pour TOUTES les
        sociétés autorisées par le contexte.
        """
        if mesure == "creances":
            factures = self.env["account.move"].search(
                [("move_type", "=", "out_invoice"), ("company_id", "=", societe.id), ("state", "=", "posted")]
            )
            return sum(factures.mapped("amount_residual"))
        articles = self.env["product.product"].search([("is_storable", "=", True)])
        return sum(articles.mapped("total_value"))

    def _solde_comptable(self, societe, mesure, jour):
        """Solde des comptes clients (account_type « asset_receivable ») ou des comptes de stock, à la date."""
        # À écrire.
        return 0.0
