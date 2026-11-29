"""Bonne correction de v09-m01."""

NOGC = {"context": {"active_test": False}}


def solve(odoo):
    # 1. Désactiver la vue qui masque le champ.
    views = odoo.search_read("ir.ui.view", [("name", "=", "sale.order.form.durcissement-interface")], ["id"])
    odoo.call("ir.ui.view", "write", ids=[v["id"] for v in views], vals={"active": False})
    # 2. Réactiver la relance quotidienne.
    cron = odoo.search_read("ir.cron", [("cron_name", "ilike", "Relance quotidienne")], ["id"], **NOGC)[0]["id"]
    odoo.call("ir.cron", "write", ids=[cron], vals={"active": True})
    # 3. Corriger le filtre de l'alerte (état « Bon de commande »).
    rule = odoo.search_read("base.automation", [("name", "=", "Alerte commande importante")], ["id"])[0]["id"]
    odoo.call("base.automation", "write", ids=[rule], vals={"filter_domain": '[("amount_total", ">", 5000000), ("state", "in", ["sale", "done"])]'})
    # 4. Brancher la confirmation sur le bon modèle d'e-mail.
    tpl = odoo.search_read("mail.template", [("name", "=", "Confirmation de commande (client)")], ["id"])[0]["id"]
    action = odoo.search_read("ir.actions.server", [("base_automation_id.name", "=", "Confirmation de commande : e-mail au client")], ["id"])[0]["id"]
    odoo.call("ir.actions.server", "write", ids=[action], vals={"template_id": tpl})
    # 5. Remettre la séquence au-delà de la dernière commande.
    seq = odoo.search_read("ir.sequence", [("code", "=", "sale.order")], ["id"])[0]["id"]
    odoo.call("ir.sequence", "write", ids=[seq], vals={"number_next_actual": 5})
