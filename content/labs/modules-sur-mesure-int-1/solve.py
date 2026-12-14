"""Bonne correction de modules-sur-mesure-int-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

`FILES` : fichiers que l'apprenant écrit dans l'espace de code (chemin → contenu).
"""

VISITE = '''\
from odoo import fields, models


class Visite(models.Model):
    _name = "academy.visite"
    _description = "Visite client"
    _order = "date desc, id desc"

    name = fields.Char("Objet", required=True)
    partner_id = fields.Many2one("res.partner", string="Client", required=True, ondelete="cascade")
    date = fields.Date(default=fields.Date.context_today)
    user_id = fields.Many2one("res.users", string="Commercial", default=lambda self: self.env.user)
    note = fields.Text()
'''

PARTNER = '''\
from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    visite_ids = fields.One2many("academy.visite", "partner_id", string="Visites")
'''

ACCES = """\
id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink
access_academy_visite_user,academy.visite utilisateur interne,model_academy_visite,base.group_user,1,1,1,0
"""

REGLES = """\
<?xml version="1.0" encoding="utf-8"?>
<odoo>
    <record id="visite_rule_own" model="ir.rule">
        <field name="name">Visites : chaque commercial voit les siennes</field>
        <field name="model_id" ref="model_academy_visite"/>
        <field name="domain_force">[('user_id', '=', user.id)]</field>
        <field name="groups" eval="[(4, ref('base.group_user'))]"/>
    </record>
    <record id="visite_rule_admin" model="ir.rule">
        <field name="name">Visites : les administrateurs voient tout</field>
        <field name="model_id" ref="model_academy_visite"/>
        <field name="domain_force">[(1, '=', 1)]</field>
        <field name="groups" eval="[(4, ref('base.group_system'))]"/>
    </record>
</odoo>
"""

VUES = """\
<?xml version="1.0" encoding="utf-8"?>
<odoo>
    <record id="view_partner_form_visites" model="ir.ui.view">
        <field name="name">res.partner.form.visites</field>
        <field name="model">res.partner</field>
        <field name="inherit_id" ref="base.view_partner_form"/>
        <field name="arch" type="xml">
            <xpath expr="//notebook" position="inside">
                <page string="Visites" name="visites">
                    <field name="visite_ids">
                        <list>
                            <field name="date"/>
                            <field name="name"/>
                            <field name="user_id"/>
                        </list>
                    </field>
                </page>
            </xpath>
        </field>
    </record>
</odoo>
"""

FILES = {
    "academy_visites/models/visite.py": VISITE,
    "academy_visites/models/partner.py": PARTNER,
    "academy_visites/security/ir.model.access.csv": ACCES,
    "academy_visites/security/visite_rules.xml": REGLES,
    "academy_visites/views/partner_views.xml": VUES,
}
