"""Bonne correction de usine-int-4 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

`FILES` : fichiers que l'apprenant écrit dans l'espace de code (chemin → contenu).
"""

from pathlib import Path

DEPART = Path(__file__).parent / "starter/plan_de_charge"

POSTE = """\
from odoo import fields, models


class MrpWorkcenter(models.Model):
    _inherit = "mrp.workcenter"

    plafond_charge = fields.Float("Plafond de charge (%)", default=85.0)
"""

VUE = """\
<?xml version="1.0" encoding="utf-8"?>
<odoo>
    <record id="mrp_workcenter_view_form_plan_de_charge" model="ir.ui.view">
        <field name="name">mrp.workcenter.form.plan.de.charge</field>
        <field name="model">mrp.workcenter</field>
        <field name="inherit_id" ref="mrp.mrp_workcenter_view"/>
        <field name="arch" type="xml">
            <xpath expr="//group[@name='capacity']" position="inside">
                <field name="plafond_charge"/>
            </xpath>
        </field>
    </record>
</odoo>
"""

NECESSAIRES = '''\
        groupes = self.env["mrp.workorder"]._read_group(
            [
                ("workcenter_id", "in", postes.ids),
                ("state", "not in", ("done", "cancel")),
                ("production_id.state", "not in", ("draft", "done", "cancel")),
                ("production_date", ">=", debut),
                ("production_date", "<", fin),
            ],
            ["workcenter_id"],
            ["duration_expected:sum"],
        )
        return {poste.id: minutes / 60 for poste, minutes in groupes}
'''

DISPONIBLES = '''\
        durees = postes._get_work_days_data_batch(debut, fin)
        return {poste_id: duree["hours"] for poste_id, duree in durees.items()}
'''

CHARGE = '''\
    @api.depends("heures_necessaires", "heures_disponibles", "workcenter_id.plafond_charge")
    def _compute_charge(self):
        """Taux de charge en %, et dépassement du plafond du poste."""
        for ligne in self:
            ouvertes = ligne.heures_disponibles
            ligne.taux_charge = 100 * ligne.heures_necessaires / ouvertes if ouvertes else 0.0
            plafond = ouvertes * ligne.workcenter_id.plafond_charge / 100
            ligne.depassement = float_compare(ligne.heures_necessaires, plafond, precision_digits=2) > 0
'''


def _plan():
    code = (DEPART / "models/plan.py").read_text(encoding="utf-8")
    vide = "        # À écrire.\n        return {}\n"
    code = code.replace(vide, NECESSAIRES, 1).replace(vide, DISPONIBLES, 1)
    code = code[: code.index('    @api.depends("heures_necessaires"')] + CHARGE
    return code.replace(
        "from odoo import Command, api, fields, models\n",
        "from odoo import Command, api, fields, models\nfrom odoo.tools import float_compare\n",
    )


FILES = {
    "plan_de_charge/models/poste.py": POSTE,
    "plan_de_charge/models/plan.py": _plan(),
    "plan_de_charge/views/poste_views.xml": VUE,
}
