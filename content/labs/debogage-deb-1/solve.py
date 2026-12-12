"""Bonne correction de debogage-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""

ALERTE = (
    "for order in records:\n"
    "    if order.amount_total > 5000000:\n"
    '        order.message_post(body="Attention : la commande dépasse le plafond de crédit autorisé.")\n'
)
MARGE = (
    "for order in records:\n"
    "    vente = sum(order.order_line.mapped('price_subtotal'))\n"
    "    if not vente:\n"
    "        continue\n"
    "    cout = sum(line.product_id.standard_price * line.product_uom_qty for line in order.order_line)\n"
    "    marge = (vente - cout) / vente * 100\n"
    '    order.message_post(body="Marge de la commande : %.1f %%" % marge)\n'
)


def _action(odoo, name):
    return odoo.search_read("ir.actions.server", [("name", "=", name)], ["id"], limit=1)[0]["id"]


def solve(odoo):
    # 1. L'alerte lisait un champ x_plafond_credit qui n'existe plus sur la fiche client : seuil fixe à la place.
    odoo.call("ir.actions.server", "write", ids=[_action(odoo, "Alerte plafond de crédit")], vals={"code": ALERTE})
    # 2. La marge divisait par le montant de vente : un devis sans montant provoquait une division par zéro.
    odoo.call("ir.actions.server", "write", ids=[_action(odoo, "Calculer la marge")], vals={"code": MARGE})
