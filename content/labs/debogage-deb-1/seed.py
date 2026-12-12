# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Deux automatisations « héritées d'un ancien prestataire » sont défectueuses.
ci = env.ref("base.ci")  # noqa: F821
xof = env.ref("base.XOF")  # noqa: F821
xof.active = True

env.company.write(  # noqa: F821
    {
        "name": "Ets Kouadio et Frères",
        "street": "Boulevard de Marseille",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 21 00 00 00",
        "currency_id": xof.id,
    }
)

clients = env["res.partner"].create(  # noqa: F821
    [
        {"name": "BTP Cocody SARL", "is_company": True, "city": "Abidjan", "country_id": ci.id},
        {"name": "Quincaillerie du Plateau", "is_company": True, "city": "Abidjan", "country_id": ci.id},
    ]
)
ciment = env["product.product"].create(  # noqa: F821
    {"name": "Ciment CPJ 45 (sac de 50 kg)", "type": "consu", "list_price": 6500, "standard_price": 5000}
)
orders = env["sale.order"]  # noqa: F821
orders.create(
    {
        "partner_id": clients[0].id,
        "order_line": [(0, 0, {"product_id": ciment.id, "product_uom_qty": 100})],
    }
)
orders.create(
    {
        "partner_id": clients[1].id,
        "order_line": [(0, 0, {"product_id": ciment.id, "product_uom_qty": 40})],
    }
)
orders.create({"partner_id": clients[1].id})  # devis encore vide : fait planter « Calculer la marge »

sale_order = env.ref("sale.model_sale_order")  # noqa: F821
state_field = env["ir.model.fields"]._get("sale.order", "state")  # noqa: F821

# 1. Automatisation : à la confirmation, alerte si la commande dépasse le plafond de crédit du client.
#    Le champ x_plafond_credit n'existe plus sur la fiche client (supprimé avec l'ancien module) : erreur.
env["base.automation"].create(  # noqa: F821
    {
        "name": "Alerte plafond de crédit à la confirmation",
        "model_id": sale_order.id,
        "trigger": "on_create_or_write",
        "trigger_field_ids": [(6, 0, [state_field.id])],
        "filter_pre_domain": "[('state', '!=', 'sale')]",
        "filter_domain": "[('state', '=', 'sale')]",
        "action_server_ids": [
            (
                0,
                0,
                {
                    "name": "Alerte plafond de crédit",
                    "model_id": sale_order.id,
                    "state": "code",
                    "code": (
                        "for order in records:\n"
                        "    plafond = order.partner_id.x_plafond_credit\n"
                        "    if plafond and order.amount_total > plafond:\n"
                        '        order.message_post(body="Attention : la commande dépasse le plafond de crédit du client.")\n'
                    ),
                },
            )
        ],
    }
)

# 2. Action du menu « Action » des commandes : division par zéro quand le devis n'a pas de montant.
env["ir.actions.server"].create(  # noqa: F821
    {
        "name": "Calculer la marge",
        "model_id": sale_order.id,
        "binding_model_id": sale_order.id,
        "binding_type": "action",
        "state": "code",
        "code": (
            "for order in records:\n"
            "    vente = sum(order.order_line.mapped('price_subtotal'))\n"
            "    cout = sum(line.product_id.standard_price * line.product_uom_qty for line in order.order_line)\n"
            "    marge = (vente - cout) / vente * 100\n"
            '    order.message_post(body="Marge de la commande : %.1f %%" % marge)\n'
        ),
    }
)
env.cr.commit()  # noqa: F821
