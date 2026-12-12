"""Bonne correction de orm-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

Comme l'apprenant : une action serveur en Python (créée puis exécutée), puis un champ calculé personnalisé.
"""

NETTOYAGE = """
anciens = env['product.product'].search([('name', 'like', '[ANCIEN]')])
anciens.write({'active': False})

fidele = env['res.partner.category'].search([('name', '=', 'Client fidèle')], limit=1)
if not fidele:
    fidele = env['res.partner.category'].create({'name': 'Client fidèle'})
for partenaire in env['res.partner'].search([('sale_order_ids.state', '=', 'sale')]):
    confirmees = partenaire.sale_order_ids.filtered(lambda commande: commande.state == 'sale')
    if len(confirmees) >= 3:
        partenaire.write({'category_id': [(4, fidele.id)]})
"""

CALCUL = """
for client in self:
    client['x_nb_commandes'] = self.env['sale.order'].search_count(
        [('partner_id', '=', client.id), ('state', '=', 'sale')]
    )
"""


def _model_id(odoo, model):
    return odoo.search_read("ir.model", [("model", "=", model)], ["id"], limit=1)[0]["id"]


def solve(odoo):
    partner_model = _model_id(odoo, "res.partner")
    action = odoo.call(
        "ir.actions.server",
        "create",
        vals_list=[{"name": "Nettoyage des données", "model_id": partner_model, "state": "code", "code": NETTOYAGE}],
    )[0]
    odoo.call("ir.actions.server", "run", ids=[action])
    odoo.call(
        "ir.model.fields",
        "create",
        vals_list=[
            {
                "name": "x_nb_commandes",
                "model_id": partner_model,
                "field_description": "Commandes confirmées",
                "ttype": "integer",
                "state": "manual",
                "compute": CALCUL,
                "depends": "sale_order_ids.state",
                "store": True,
            }
        ],
    )
