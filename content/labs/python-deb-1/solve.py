"""Bonne correction de python-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

`FILES` : fichiers que l'apprenant écrit dans l'espace de code (chemin → contenu).
"""

LIVRAISON = '''\
import math

from odoo import api, models
from odoo.exceptions import UserError

TARIF_DE_BASE = 1500
SEUIL_KG = 5
PRIX_KG_SUPPLEMENTAIRE = 200


class Livraison(models.AbstractModel):
    _name = "academy.livraison"
    _description = "Calcul des frais de livraison"

    @api.model
    def poids_par_commune(self, colis):
        """Poids total par commune (nom nettoyé, colis de poids nul ou négatif ignorés)."""
        propres = [(c["commune"].strip().title(), c["poids"]) for c in colis if c["poids"] > 0]
        return {commune: sum(poids for nom, poids in propres if nom == commune) for commune, _ in propres}

    @api.model
    def tarif(self, poids_kg):
        """Frais de livraison en francs CFA."""
        if isinstance(poids_kg, bool) or not isinstance(poids_kg, int | float) or poids_kg <= 0:
            raise UserError("Poids invalide : indiquez un nombre de kilos supérieur à zéro.")
        kilos_en_plus = max(0, math.ceil(poids_kg - SEUIL_KG))
        return TARIF_DE_BASE + kilos_en_plus * PRIX_KG_SUPPLEMENTAIRE
'''

EXPRESS = '''\
from odoo import api, models


class LivraisonExpress(models.AbstractModel):
    _inherit = "academy.livraison"

    @api.model
    def tarif(self, poids_kg, express=False):
        """Tarif d'origine, majoré de 50 % en livraison express."""
        prix = super().tarif(poids_kg)
        return prix * 3 // 2 if express else prix
'''

FILES = {
    "academy_livraison/models/livraison.py": LIVRAISON,
    "academy_livraison/models/express.py": EXPRESS,
}
