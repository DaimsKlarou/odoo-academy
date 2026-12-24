# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
from datetime import date

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Négoce Cacao Lagunaire",
        "street": "Zone portuaire",
        "city": "Abidjan",
        "country_id": ci.id,
    }
)
# Plan comptable ivoirien SYSCOHADA (XOF, TVA 18 %), avant toute écriture.
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Partner = env["res.partner"]  # noqa: F821
Product = env["product.product"]  # noqa: F821
Account = env["account.account"]  # noqa: F821

# La banque a ses comptes en suspens : un paiement confirmé produit son écriture.
entrant = Account.search([("code", "=", "521003")], limit=1)
sortant = Account.search([("code", "=", "521004")], limit=1)
banque = env["account.journal"].search([("type", "=", "bank"), ("company_id", "=", company.id)], limit=1)  # noqa: F821
banque.inbound_payment_method_line_ids.payment_account_id = entrant
banque.outbound_payment_method_line_ids.payment_account_id = sortant

sacherie = Partner.create({"name": "Sacherie du Comoé", "is_company": True, "city": "Abidjan", "country_id": ci.id})
ficelles = Partner.create(
    {"name": "Ficelles & Cordages Ébrié", "is_company": True, "city": "Abidjan", "country_id": ci.id}
)

sac = Product.create(
    {
        "name": "Sac de jute 65 kg",
        "type": "consu",
        "purchase_method": "purchase",  # facturable dès la commande : le lab ne porte pas sur la réception
        "standard_price": 950,
        "seller_ids": [(0, 0, {"partner_id": sacherie.id, "price": 950})],
    }
)
Product.create(
    {
        "name": "Ficelle de couture, bobine",
        "type": "consu",
        "purchase_method": "purchase",
        "standard_price": 2500,
        "seller_ids": [(0, 0, {"partner_id": ficelles.id, "price": 2500})],
    }
)

# Facture de la campagne précédente, en litige : elle ne doit être ni payée, ni modifiée.
litige = env["account.move"].create(  # noqa: F821
    {
        "move_type": "in_invoice",
        "partner_id": sacherie.id,
        "ref": "SC-2026-090",
        "invoice_date": date(2026, 9, 15),
        "invoice_line_ids": [(0, 0, {"product_id": sac.id, "quantity": 100, "price_unit": 950})],
    }
)
litige.action_post()
env.cr.commit()  # noqa: F821
