"""Bonne correction de assurance-int-4 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

`FILES` : fichiers que l'apprenant écrit dans l'espace de code (chemin → contenu).
"""

from pathlib import Path

DEPART = Path(__file__).parent / "starter/calcul_indemnite/models"

PRORATA = '''\
    def _fin_couverture(self):
        """Dernier jour couvert : l'échéance, ou la veille de la résiliation si elle vient avant."""
        self.ensure_one()
        if not self.date_resiliation:
            return self.date_echeance
        return min(self.date_echeance, self.date_resiliation - timedelta(days=1))

    @api.depends("prime_annuelle", "prime_payee", "date_effet", "date_echeance", "date_resiliation")
    def _compute_prorata(self):
        """Prime acquise à l'assureur et trop-perçu à rembourser, au jour près."""
        for contrat in self:
            acquise = 0.0
            if contrat.date_effet and contrat.date_echeance:
                jours = (contrat.date_echeance - contrat.date_effet).days + 1
                couverts = max(0, (contrat._fin_couverture() - contrat.date_effet).days + 1)
                prorata = contrat.prime_annuelle * couverts / jours if jours > 0 else 0.0
                acquise = float_round(prorata, precision_digits=0)
            contrat.prime_acquise = acquise
            contrat.prime_a_rembourser = max(0.0, contrat.prime_payee - acquise)
'''

CALCUL = '''\
    def _etapes(self):
        """Les quatre montants et le motif, dans l'ordre du ticket. Ne modifie rien : facile à tester."""
        self.ensure_one()
        contrat, garantie = self.contrat_id, self.garantie_id
        if not contrat.date_effet <= self.date_survenance <= contrat._fin_couverture():
            return dict.fromkeys(ETAPES, 0.0) | {"motif": "Sinistre survenu hors de la période de couverture"}
        montant = self.montant_dommage
        if garantie.regle_proportionnelle and 0 < contrat.valeur_assuree < self.valeur_reelle:
            montant = montant * contrat.valeur_assuree / self.valeur_reelle
        apres_taux = montant * garantie.taux / 100
        apres_franchise = max(0.0, apres_taux - garantie.franchise)
        indemnite = apres_franchise
        if garantie.plafond:
            indemnite = min(indemnite, max(0.0, garantie.plafond - self._deja_valide()))
        return {
            "apres_proportionnelle": montant,
            "apres_taux": apres_taux,
            "apres_franchise": apres_franchise,
            "indemnite": float_round(indemnite, precision_digits=0),
            "motif": False,
        }

    def _deja_valide(self):
        """Indemnités déjà validées du même contrat, pour la même garantie."""
        domaine = [
            ("contrat_id", "=", self.contrat_id.id),
            ("garantie_id", "=", self.garantie_id.id),
            ("etat", "=", "valide"),
            ("id", "!=", self.id),
        ]
        return self._read_group(domaine, [], ["indemnite:sum"])[0][0]

    def action_calculer(self):
        """Remplit les étapes des dossiers encore ouverts. Un dossier validé ne change plus."""
        for sinistre in self.filtered(lambda s: s.etat != "valide"):
            sinistre.write(sinistre._etapes())
        return True

'''


def _contrat():
    code = (DEPART / "contrat.py").read_text(encoding="utf-8")
    code = code[: code.index("    # Les montants sont enregistrés")] + PRORATA
    return code.replace(
        "from odoo import api, fields, models\n",
        "from datetime import timedelta\n\nfrom odoo import api, fields, models\nfrom odoo.tools import float_round\n",
    )


def _sinistre():
    code = (DEPART / "sinistre.py").read_text(encoding="utf-8")
    code = code[: code.index("    def action_calculer")] + CALCUL + code[code.index("    def action_valider") :]
    etapes = 'ETAPES = ("apres_proportionnelle", "apres_taux", "apres_franchise", "indemnite")\n'
    return code.replace(
        "from odoo import fields, models\n",
        f"from odoo import fields, models\nfrom odoo.tools import float_round\n\n{etapes}",
    )


FILES = {
    "calcul_indemnite/models/contrat.py": _contrat(),
    "calcul_indemnite/models/sinistre.py": _sinistre(),
}
