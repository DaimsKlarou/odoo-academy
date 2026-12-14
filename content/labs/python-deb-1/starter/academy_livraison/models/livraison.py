from odoo import api, models
from odoo.exceptions import UserError  # noqa: F401  (utile pour la fonction tarif)


class Livraison(models.AbstractModel):
    _name = "academy.livraison"
    _description = "Calcul des frais de livraison"

    @api.model
    def poids_par_commune(self, colis):
        """Regroupe le poids des colis par commune.

        `colis` est une liste de dictionnaires, par exemple {"commune": " cocody ", "poids": 2.5}.
        Il faut renvoyer un dictionnaire {commune: poids total} :
        - le nom de la commune est nettoyé (espaces retirés) et écrit avec une majuscule à chaque mot ;
        - un colis dont le poids est nul ou négatif est ignoré.
        Exemple : [{"commune": " cocody ", "poids": 2}, {"commune": "COCODY", "poids": 1}] donne {"Cocody": 3}
        """
        raise NotImplementedError("À écrire : poids_par_commune")

    @api.model
    def tarif(self, poids_kg):
        """Frais de livraison, en francs CFA, d'un colis de `poids_kg` kilos.

        - 1 500 F jusqu'à 5 kg compris ;
        - puis 200 F par kilo supplémentaire entamé (5,2 kg compte pour 6 kg : 1 700 F) ;
        - un poids nul, négatif ou qui n'est pas un nombre est refusé avec une UserError
          dont le message commence par « Poids invalide ».
        """
        raise NotImplementedError("À écrire : tarif")
