from odoo import api, fields, models

from .grille import TYPES


class FraisConteneur(models.Model):
    _name = "frais.conteneur"
    _description = "Conteneur suivi"
    _order = "date_dechargement desc, id desc"

    name = fields.Char("Numéro", required=True)
    client_id = fields.Many2one("res.partner", "Client")
    compagnie_id = fields.Many2one("res.partner", "Compagnie", required=True, ondelete="restrict")
    type_conteneur = fields.Selection(TYPES, "Type", required=True, default="20")
    date_dechargement = fields.Date("Déchargé le")
    date_sortie = fields.Date("Sorti du port le")
    date_retour = fields.Date("Rendu vide le")
    arrete_au = fields.Date("Arrêté au", required=True, default=fields.Date.context_today)
    # Chaque étape est gardée : l'agent doit pouvoir expliquer le montant au client.
    jours_port = fields.Integer("Jours au port", readonly=True)
    jours_port_factures = fields.Integer("Jours de surestaries facturés", readonly=True)
    surestaries = fields.Float("Surestaries", readonly=True)
    limite_sortie = fields.Date("Dernier jour sans frais au port", readonly=True)
    jours_dehors = fields.Integer("Jours hors du port", readonly=True)
    jours_dehors_factures = fields.Integer("Jours de détention facturés", readonly=True)
    detention = fields.Float("Détention", readonly=True)
    limite_retour = fields.Date("Dernier jour sans frais pour le vide", readonly=True)
    total = fields.Float("Total", compute="_compute_total", store=True)
    etat = fields.Selection(
        [("ouvert", "Ouvert"), ("facture", "Facturé")], "État", default="ouvert", required=True, readonly=True
    )

    @api.depends("surestaries", "detention")
    def _compute_total(self):
        """Fourni : rien à changer ici."""
        for conteneur in self:
            conteneur.total = conteneur.surestaries + conteneur.detention

    def action_calculer(self):
        """Remplit les jours, les montants et les dates limites, selon les règles du ticket."""
        for conteneur in self:
            # À écrire. Les grilles sont dans « frais.grille », leurs tarifs dans grille.palier_ids.
            conteneur.write(
                {
                    "jours_port": 0,
                    "jours_port_factures": 0,
                    "surestaries": 0.0,
                    "limite_sortie": False,
                    "jours_dehors": 0,
                    "jours_dehors_factures": 0,
                    "detention": 0.0,
                    "limite_retour": False,
                }
            )
        return True

    def action_facturer(self):
        """Calcule puis fige les montants. Fourni : rien à changer ici."""
        for conteneur in self:
            conteneur.action_calculer()
            conteneur.etat = "facture"
        return True
