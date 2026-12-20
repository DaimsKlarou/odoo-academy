"""Bonne correction de v01-m02 : portefeuilles refermés, riz en coût moyen, plafond de crédit bloquant."""

# Exécuté dans Odoo par l'automatisation, à la confirmation d'une commande (state draft/sent → sale).
CREDIT_CHECK = """
partner = record.partner_id.commercial_partner_id.sudo()
encours = partner.credit + partner.credit_to_invoice
if partner.credit_limit and encours > partner.credit_limit and not env.user.has_group('sales_team.group_sale_manager'):
    raise UserError(
        "Plafond de crédit dépassé pour %s : la commande doit être confirmée par un responsable commercial."
        % partner.name
    )
"""


def _one(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def solve(odoo):
    all_leads = odoo.search_read(
        "ir.model.data", [("module", "=", "sales_team"), ("name", "=", "group_sale_salesman_all_leads")], ["res_id"]
    )[0]["res_id"]
    sellers = [_one(odoo, "res.users", [("login", "=", login)]) for login in ("k.traore", "a.yao")]
    odoo.call("res.users", "write", ids=sellers, vals={"group_ids": [(3, all_leads)]})

    category = _one(odoo, "product.category", [("name", "=", "Alimentaire sec")])
    odoo.call("product.category", "write", ids=[category], vals={"property_cost_method": "average"})

    # Sans ce réglage, Odoo 19 ne compte pas les commandes à facturer dans l'encours (credit_to_invoice = 0).
    company = odoo.search_read("res.company", [], ["id"], limit=1)[0]["id"]
    odoo.call("res.company", "write", ids=[company], vals={"account_use_credit_limit": True})

    sale_order = _one(odoo, "ir.model", [("model", "=", "sale.order")])
    odoo.call(
        "base.automation",
        "create",
        vals_list=[
            {
                "name": "Plafond de crédit : approbation du responsable",
                "model_id": sale_order,
                "trigger": "on_create_or_write",
                "filter_pre_domain": "[('state', 'in', ['draft', 'sent'])]",
                "filter_domain": "[('state', '=', 'sale')]",
                "action_server_ids": [
                    (
                        0,
                        0,
                        {
                            "name": "Refuser la confirmation au-delà du plafond",
                            "model_id": sale_order,
                            "usage": "base_automation",
                            "state": "code",
                            "code": CREDIT_CHECK,
                        },
                    )
                ],
            }
        ],
    )
