from odoo import fields, models
from odoo.tools import SQL


class AnalyseVente(models.Model):
    _name = "analyse.vente"
    _description = "Analyse des ventes"
    _auto = False  # pas de table : les lignes viennent de la requête ci-dessous, en lecture seule
    _order = "date_facture, id"
    _rec_name = "facture_id"

    facture_id = fields.Many2one("account.move", "Facture", readonly=True)
    date_facture = fields.Date("Date de facture", readonly=True)
    client_id = fields.Many2one("res.partner", "Client", readonly=True)
    product_id = fields.Many2one("product.product", "Article", readonly=True)
    categ_id = fields.Many2one("product.category", "Famille", readonly=True)
    company_id = fields.Many2one("res.company", "Société", readonly=True)
    currency_id = fields.Many2one("res.currency", "Devise de la société", readonly=True)
    quantite = fields.Float("Quantité (unités)", readonly=True)
    montant_brut = fields.Monetary("Brut HT", readonly=True)
    remise = fields.Monetary("Remise", readonly=True)
    montant_net = fields.Monetary("Net HT", readonly=True)

    # Données lues par la requête : Odoo les enregistre en base avant de l'exécuter.
    _depends = {
        "account.move": ["state", "move_type", "invoice_date", "partner_id", "ref"],
        "account.move.line": ["move_id", "product_id", "quantity", "price_unit", "price_subtotal", "display_type"],
        "product.product": ["product_tmpl_id"],
        "product.template": ["categ_id"],
    }

    @property
    def _table_query(self):
        """Première version de votre collègue : elle s'installe, mais ses chiffres sont faux.

        Colonnes attendues : une par champ ci-dessus, plus `id`, unique (celui de la ligne de facture convient).

        Tables utiles :
        - account_move : state, move_type, invoice_date, ref, commercial_partner_id, amount_total,
          invoice_currency_rate (unités de la devise de la facture pour 1 FCFA) ;
        - account_move_line : display_type ('product' pour une ligne de vente, 'tax', 'payment_term'…), quantity,
          price_unit, discount (en %), price_subtotal (devise de la facture), balance (FCFA, débit moins crédit) ;
        - uom_uom : factor, le nombre d'unités de référence contenues dans l'unité.
        """
        return SQL(
            """
            SELECT line.id AS id,
                   move.id AS facture_id,
                   move.invoice_date AS date_facture,
                   move.partner_id AS client_id,
                   line.product_id AS product_id,
                   template.categ_id AS categ_id,
                   move.company_id AS company_id,
                   company.currency_id AS currency_id,
                   line.quantity AS quantite,
                   line.price_subtotal AS montant_brut,
                   0.0 AS remise,
                   line.price_subtotal AS montant_net
              FROM account_move_line line
              JOIN account_move move ON move.id = line.move_id
              JOIN res_company company ON company.id = move.company_id
              JOIN product_product product ON product.id = line.product_id
              JOIN product_template template ON template.id = product.product_tmpl_id
             WHERE move.move_type = 'out_invoice'
            """
        )
