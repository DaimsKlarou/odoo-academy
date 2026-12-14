from odoo import api, models


class LivraisonExpress(models.AbstractModel):
    _inherit = "academy.livraison"

    @api.model
    def tarif(self, poids_kg, express=False):
        """Même tarif que le modèle d'origine, majoré de 50 % en livraison express.

        Réutilisez le tarif d'origine au lieu de recopier son calcul : l'objectif 3 du ticket vous dit comment
        appeler la méthode du modèle parent.
        """
        raise NotImplementedError("À écrire : tarif express")
