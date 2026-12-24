from odoo import fields, models  # noqa: F401  (fields servira à déclarer le plafond)


class MrpWorkcenter(models.Model):
    _inherit = "mrp.workcenter"

    # À écrire : le champ « plafond_charge », un pourcentage propre à chaque poste, 85 par défaut.
    # Affichez-le ensuite dans views/poste_views.xml, pour que l'atelier puisse le régler.
