"""Scénario v09-m01 : cinq dysfonctionnements d'automatismes (vue qui masque un champ, tâche planifiée désactivée,
automatisation au filtre erroné, modèle d'e-mail cassé, séquence remise à 1) et des éléments laissés volontairement tels quels."""


def _xmlid(odoo, module, name):
    return odoo.search_read("ir.model.data", [("module", "=", module), ("name", "=", name)], ["res_id"], limit=1)[0]["res_id"]


def _model(odoo, name):
    return odoo.search_read("ir.model", [("model", "=", name)], ["id"], limit=1)[0]["id"]


def _field(odoo, model, name):
    return odoo.search_read("ir.model.fields", [("model", "=", model), ("name", "=", name)], ["id"], limit=1)[0]["id"]


def seed(odoo):
    ciment = odoo.search_read("product.product", [("default_code", "=", "CIM-50")], ["id"], limit=1)[0]["id"]
    fer = odoo.search_read("product.product", [("default_code", "=", "FER-10")], ["id"], limit=1)[0]["id"]
    partner = odoo.call(
        "res.partner",
        "create",
        vals_list=[{"name": "Résidence Marcory Immobilier", "email": "achats@marcory-immo.test", "is_company": True}],
    )[0]

    # Commandes S00001 à S00004 : trois devis et une grosse commande confirmée (6,5 millions de F).
    orders = []
    for qty_c, qty_f in ((20, 10), (35, 0), (10, 40), (1000, 0)):
        lines = [(0, 0, {"product_id": ciment, "product_uom_qty": qty_c})]
        if qty_f:
            lines.append((0, 0, {"product_id": fer, "product_uom_qty": qty_f}))
        orders.append(odoo.call("sale.order", "create", vals_list=[{"partner_id": partner, "order_line": lines}])[0])
    odoo.call("sale.order", "action_confirm", ids=[orders[3]])

    # Les automatismes sont créés APRÈS les commandes pour ne pas perturber le seed.
    # 4. Modèle d'e-mail erroné : l'automatisation de confirmation utilise le modèle de relance de devis.
    sale_model_id = _model(odoo, "sale.order")
    odoo.call(
        "mail.template",
        "create",
        vals_list=[
            {
                "name": "Confirmation de commande (client)",
                "model_id": sale_model_id,
                "subject": "Votre commande {{ object.name }} est confirmée",
                "email_to": "{{ object.partner_id.email }}",
                "body_html": '<p>Bonjour <t t-out="object.partner_id.name"/>,</p>'
                '<p>Nous confirmons votre commande <t t-out="object.name"/> d\'un montant de '
                '<t t-out="object.amount_total"/> F CFA.</p><p>Merci de votre confiance.</p>',
            },
            {
                "name": "Relance : devis en attente de signature",
                "model_id": sale_model_id,
                "subject": "Rappel : votre devis {{ object.name }} attend votre signature",
                "email_to": "{{ object.partner_id.email }}",
                "body_html": '<p>Bonjour <t t-out="object.partner_id.name"/>,</p>'
                '<p>Votre devis <t t-out="object.name"/> est toujours en attente de votre signature. '
                'Merci de le signer pour valider la commande.</p>',
            },
        ],
    )
    template = odoo.search_read("mail.template", [("name", "=", "Relance : devis en attente de signature")], ["id"])[0]["id"]
    sale_model = _model(odoo, "sale.order")
    odoo.call(
        "base.automation",
        "create",
        vals_list=[
            {
                "name": "Confirmation de commande : e-mail au client",
                "model_id": sale_model,
                "trigger": "on_create_or_write",
                "trigger_field_ids": [(6, 0, [_field(odoo, "sale.order", "state")])],
                "filter_domain": '[("state", "=", "sale")]',
                "action_server_ids": [
                    (0, 0, {"name": "Envoyer la confirmation", "model_id": sale_model, "state": "mail_post",
                            "template_id": template, "mail_post_method": "email", "usage": "base_automation"})
                ],
            },
            # 3. Alerte « grosse commande » : filtre sur l'état « Verrouillé » (done) au lieu de « Bon de commande » (sale).
            {
                "name": "Alerte commande importante",
                "model_id": sale_model,
                "trigger": "on_create_or_write",
                "filter_domain": '[("amount_total", ">", 5000000), ("state", "=", "done")]',
                "action_server_ids": [
                    (0, 0, {"name": "Prévenir la direction", "model_id": sale_model, "state": "code", "usage": "base_automation",
                            "code": 'record.message_post(body="Commande supérieure à 5 000 000 F : validation de la direction requise.")'})
                ],
            },
            # Automatisation saine, à laisser telle quelle.
            {
                "name": "Nouveau contact : trace de création",
                "model_id": _model(odoo, "res.partner"),
                "trigger": "on_create",
                "action_server_ids": [
                    (0, 0, {"name": "Tracer la création", "model_id": _model(odoo, "res.partner"), "state": "code",
                            "usage": "base_automation", "code": 'log("Nouveau contact créé : %s" % record.display_name)'})
                ],
            },
        ],
    )

    # 2. Tâches planifiées : relance quotidienne désactivée ; synchro caisse arrêtée volontairement ; rapport sain.
    move_model = _model(odoo, "account.move")
    code_relance = (
        'n = env["account.move"].search_count([("move_type", "=", "out_invoice"), ("payment_state", "!=", "paid"), '
        '("invoice_date_due", "<", datetime.date.today())])\nlog("Relance des factures échues : %s à relancer" % n)'
    )
    odoo.call(
        "ir.cron",
        "create",
        vals_list=[
            {"name": "Relance quotidienne des factures échues", "model_id": move_model, "state": "code",
             "code": code_relance, "interval_number": 1, "interval_type": "days", "active": False},
            {"name": "Synchronisation avec l'ancien logiciel de caisse (arrêtée à la migration)", "model_id": move_model,
             "state": "code", "code": 'log("Synchronisation caisse")', "interval_number": 1, "interval_type": "hours",
             "active": False},
            {"name": "Rapport hebdomadaire des stocks", "model_id": _model(odoo, "stock.quant"), "state": "code",
             "code": 'log("Rapport de stock : %s lignes" % env["stock.quant"].search_count([]))',
             "interval_number": 1, "interval_type": "weeks", "active": True},
        ],
    )

    # 1. Vue héritée qui masque « Conditions de paiement » sur le formulaire de devis.
    odoo.call(
        "ir.ui.view",
        "create",
        vals_list=[
            {
                "name": "sale.order.form.durcissement-interface",
                "model": "sale.order",
                "inherit_id": _xmlid(odoo, "sale", "view_order_form"),
                "mode": "extension",
                "arch": '<data><xpath expr="//field[@name=\'payment_term_id\']" position="attributes">'
                '<attribute name="invisible">1</attribute></xpath></data>',
            }
        ],
    )

    # 5. Séquence des commandes remise à 1 alors que S00001 à S00004 existent.
    seq = odoo.search_read("ir.sequence", [("code", "=", "sale.order")], ["id"], limit=1)[0]["id"]
    odoo.call("ir.sequence", "write", ids=[seq], vals={"number_next_actual": 1})
