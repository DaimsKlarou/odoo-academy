# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
from datetime import date

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Rônier Fibre SARL",
        "street": "Boulevard Latrille",
        "city": "Abidjan",
        "country_id": ci.id,
    }
)
# Plan comptable ivoirien SYSCOHADA (XOF, TVA 18 %), avant toute écriture.
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

# Les tâches planifiées du module dépendent de la date du jour (factures, relances, résiliations) : arrêtées.
for name in (
    "account_analytic_cron",
    "account_analytic_cron_for_invoice",
    "send_payment_reminder",
    "ir_cron_sale_subscription_update_kpi",
):
    env.ref(f"sale_subscription.{name}").active = False  # noqa: F821

mensuel = env.ref("sale_subscription.subscription_plan_month")  # noqa: F821
cinq_ans = env["sale.subscription.plan"].create(  # noqa: F821
    {"name": "Engagement 5 ans", "billing_period_value": 5, "billing_period_unit": "year"}
)


def formule(name, prix):
    return (
        env["product.template"]  # noqa: F821
        .create(
            {
                "name": name,
                "type": "service",
                "recurring_invoice": True,
                "subscription_rule_ids": [
                    (0, 0, {"plan_id": plan.id, "compute_price": "fixed", "fixed_price": montant})
                    for plan, montant in prix
                ],
            }
        )
        .product_variant_id
    )


fibre50 = formule("Fibre 50 Mb/s", [(mensuel, 25000)])
fibre100 = formule("Fibre 100 Mb/s", [(mensuel, 40000), (cinq_ans, 2100000)])
formule("Adresse IP fixe", [(mensuel, 6000), (cinq_ans, 300000)])


def client(name):
    return env["res.partner"].create(  # noqa: F821
        {"name": name, "is_company": True, "city": "Abidjan", "country_id": ci.id}
    )


def abonnement(name, produit, plan, periodes, payees):
    """Abonnement confirmé et facturé à chaque date de `periodes` ; les `payees` premières factures sont réglées."""
    order = env["sale.order"].create(  # noqa: F821
        {
            "partner_id": client(name).id,
            "plan_id": plan.id,
            "start_date": periodes[0],
            "order_line": [(0, 0, {"product_id": produit.id, "product_uom_qty": 1})],
        }
    )
    order.action_confirm()
    for rang, jour in enumerate(periodes):
        facture = order._create_invoices()
        facture.invoice_date = jour
        facture.action_post()
        if rang < payees:
            env["account.payment.register"].with_context(  # noqa: F821
                active_model="account.move", active_ids=facture.ids
            ).create({"payment_date": jour})._create_payments()
    return order


banque = env["account.journal"].search([("type", "=", "bank"), ("company_id", "=", company.id)], limit=1)  # noqa: F821
banque.inbound_payment_method_line_ids.payment_account_id = env["account.account"].search(  # noqa: F821
    [("code", "=", "521003")], limit=1
)

automne = [date(2026, 9, 1), date(2026, 10, 1), date(2026, 11, 1), date(2026, 12, 1)]
abonnement("Groupe Scolaire Les Flamboyants", fibre100, cinq_ans, [date(2026, 1, 1)], 1)
abonnement("Restaurant Le Bélier Doré", fibre50, mensuel, automne[:2], 0)
abonnement("Boutique Perle Rose", fibre50, mensuel, automne, 3)
studio = abonnement("Studio Photo Horizon", fibre100, mensuel, automne[:3], 3)
studio.set_close(close_reason_id=env.ref("sale_subscription.close_reason_5").id)  # noqa: F821
abonnement("Auto-École du Carrefour", fibre50, mensuel, automne, 4)
abonnement("Résidence Hôtelière Les Embruns", fibre100, mensuel, automne, 4)
env.cr.commit()  # noqa: F821
