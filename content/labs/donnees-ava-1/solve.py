"""Bonne correction de donnees-ava-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

`FILES` : fichiers que l'apprenant écrit dans l'espace de code (chemin → contenu).
"""

from pathlib import Path

DEPART = Path(__file__).parent / "starter/photo_mensuelle"

UNICITE = """\
    calcule_le = fields.Datetime("Calculée le", readonly=True)

    _photo_unique = models.Constraint(
        "UNIQUE(date_photo, company_id, mesure)",
        "Il existe déjà une photo de cette mesure pour cette société et cette date.",
    )
"""

PRENDRE = '''\
        """Photographie chaque mesure de chaque société à `date_photo`. Relancer met à jour, sauf les photos figées."""
        jour = fields.Date.to_date(date_photo)
        for societe in self.env["res.company"].sudo().search([]):
            for mesure in ("creances", "stock"):
                photo = self.search(
                    [("date_photo", "=", jour), ("company_id", "=", societe.id), ("mesure", "=", mesure)]
                )
                if photo.figee:
                    continue
                montant = self._mesurer(societe, mesure, jour)
                groupe = self.env.ref("base.XOF")
                valeurs = {
                    "montant": montant,
                    "solde_comptable": self._solde_comptable(societe, mesure, jour),
                    "montant_groupe": societe.currency_id._convert(montant, groupe, societe, jour),
                    "calcule_le": fields.Datetime.now(),
                }
                if photo:
                    photo.write(valeurs)
                else:
                    self.create({"date_photo": jour, "company_id": societe.id, "mesure": mesure, **valeurs})
        return True

    def _mesurer(self, societe, mesure, jour):
        """Valeur de la mesure à la date, dans la monnaie de la société."""
        seule = self.sudo().with_context(allowed_company_ids=societe.ids)
        if mesure == "stock":
            articles = seule.env["product.product"].with_context(active_test=False).search([("is_storable", "=", True)])
            return sum(articles.with_context(to_date=jour).mapped("total_value"))
        lignes = seule.env["account.move.line"].search(
            [
                ("company_id", "=", societe.id),
                ("parent_state", "=", "posted"),
                ("move_id.move_type", "in", ("out_invoice", "out_refund")),
                ("account_type", "=", "asset_receivable"),
                ("date", "<=", jour),
            ]
        )
        reste = sum(lignes.mapped("balance"))
        reste -= sum(lignes.matched_credit_ids.filtered(lambda p: p.max_date <= jour).mapped("amount"))
        reste += sum(lignes.matched_debit_ids.filtered(lambda p: p.max_date <= jour).mapped("amount"))
        return reste

    def _solde_comptable(self, societe, mesure, jour):
        """Solde des comptes clients ou des comptes de stock, à la date."""
        seule = self.sudo().with_context(allowed_company_ids=societe.ids)
        if mesure == "stock":
            return sum(seule.env["res.company"].browse(societe.id).stock_accounting_value(at_date=jour).values())
        domaine = [
            ("company_id", "=", societe.id),
            ("parent_state", "=", "posted"),
            ("account_type", "=", "asset_receivable"),
            ("date", "<=", jour),
        ]
        return seule.env["account.move.line"]._read_group(domaine, [], ["balance:sum"])[0][0]
'''

REGLE = """\
<?xml version="1.0" encoding="utf-8"?>
<odoo>
    <record id="photo_mesure_rule_societe" model="ir.rule">
        <field name="name">Photo : sociétés autorisées</field>
        <field name="model_id" ref="model_photo_mesure"/>
        <field name="domain_force">[('company_id', 'in', company_ids)]</field>
    </record>
</odoo>
"""


def _photo():
    code = (DEPART / "models/photo.py").read_text(encoding="utf-8")
    code = code[: code.index('        """Photographie chaque mesure')] + PRENDRE
    return code.replace('    calcule_le = fields.Datetime("Calculée le", readonly=True)\n', UNICITE)


FILES = {
    "photo_mensuelle/models/photo.py": _photo(),
    "photo_mensuelle/security/photo_rules.xml": REGLE,
}
