import base64

from odoo import fields, models

ENTETE = ["mois", "famille", "quantite", "brut", "remise", "net"]


class AnalyseExport(models.Model):
    _name = "analyse.export"
    _description = "Export des ventes"
    _order = "date_debut desc, id desc"

    name = fields.Char("Nom", required=True)
    date_debut = fields.Date("Du", required=True)
    date_fin = fields.Date("Au", required=True)
    fichier = fields.Binary("Fichier", readonly=True, attachment=True)
    nom_fichier = fields.Char("Nom du fichier", readonly=True)

    def action_exporter(self):
        """Écrit le fichier. Fourni : vous n'avez normalement rien à changer ici."""
        for export in self:
            export.write(
                {
                    "fichier": base64.b64encode(export._contenu().encode("utf-8")),
                    "nom_fichier": f"ventes_{export.date_debut}_{export.date_fin}.csv",
                }
            )
        return True

    def _contenu(self):
        """Texte du fichier CSV : l'en-tête, puis une ligne par mois et par famille.

        La source est le rapport analyse.vente, de `date_debut` à `date_fin` comprises : le fichier et l'écran doivent
        donner le même total. Piste : le module `csv` de Python écrit dans un `io.StringIO`.
        """
        self.ensure_one()
        # À écrire.
        return ";".join(ENTETE) + "\n"
