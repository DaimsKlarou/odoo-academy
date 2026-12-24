"""Bonne correction de transit-int-3 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

`FILES` : fichiers que l'apprenant écrit dans l'espace de code (chemin → contenu).
"""

from pathlib import Path

DEPART = Path(__file__).parent / "starter/frais_conteneur/models/conteneur.py"

CALCUL = '''\
    def _grille(self, nature, jour):
        """La dernière grille entrée en vigueur au jour 1 du frais (vide s'il n'y en a pas)."""
        self.ensure_one()
        return self.env["frais.grille"].search(
            [
                ("compagnie_id", "=", self.compagnie_id.id),
                ("type_conteneur", "=", self.type_conteneur),
                ("nature", "=", nature),
                ("date_debut", "<=", jour),
            ],
            order="date_debut desc",
            limit=1,
        )

    def _frais(self, nature, debut, fin):
        """Jours comptés, jours facturés, montant et dernier jour gratuit, de `debut` à `fin` compris."""
        if not debut:
            return 0, 0, 0.0, False
        jours = max(0, (fin - debut).days + 1)
        grille = self._grille(nature, debut)
        if not grille and jours:
            # On refuse : un montant à 0 ferait croire que rien n'est dû.
            raise UserError(f"{self.name} : aucune grille ({nature}) en vigueur au {debut:%d/%m/%Y}.")
        if not grille:
            return 0, 0, 0.0, False
        factures = max(0, jours - grille.jours_franchise)
        montant = 0.0
        plafond = factures
        for palier in grille.palier_ids.sorted("a_partir_de", reverse=True):
            dans_palier = max(0, plafond - palier.a_partir_de + 1)
            montant += dans_palier * palier.tarif_jour
            plafond -= dans_palier
        return jours, factures, montant, debut + timedelta(days=grille.jours_franchise - 1)

    def action_calculer(self):
        """Remplit les jours, les montants et les dates limites. Un conteneur facturé ne change plus."""
        for conteneur in self.filtered(lambda c: c.etat != "facture"):
            arrivee, sortie = conteneur.date_dechargement, conteneur.date_sortie
            port = conteneur._frais("surestaries", arrivee, sortie or conteneur.arrete_au)
            lendemain = arrivee and sortie and sortie + timedelta(days=1)
            dehors = conteneur._frais("detention", lendemain, conteneur.date_retour or conteneur.arrete_au)
            champs_port = ("jours_port", "jours_port_factures", "surestaries", "limite_sortie")
            champs_dehors = ("jours_dehors", "jours_dehors_factures", "detention", "limite_retour")
            conteneur.write(dict(zip(champs_port + champs_dehors, port + dehors, strict=True)))
        return True

'''


def _conteneur():
    code = DEPART.read_text(encoding="utf-8")
    code = code[: code.index("    def action_calculer")] + CALCUL + code[code.index("    def action_facturer") :]
    return code.replace(
        "from odoo import api, fields, models\n",
        "from datetime import timedelta\n\nfrom odoo import api, fields, models\n"
        "from odoo.exceptions import UserError\n",
    )


FILES = {"frais_conteneur/models/conteneur.py": _conteneur()}
