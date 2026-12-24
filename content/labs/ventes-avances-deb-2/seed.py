# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
from datetime import date

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Menuiserie Bingerville",
        "street": "Boulevard de France",
        "city": "Abidjan",
        "country_id": ci.id,
    }
)
# Plan comptable ivoirien SYSCOHADA (XOF, TVA 18 %), avant toute écriture.
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Partner = env["res.partner"]  # noqa: F821
Move = env["account.move"]  # noqa: F821
Payment = env["account.payment"]  # noqa: F821
Account = env["account.account"]  # noqa: F821

entrant = Account.search([("code", "=", "521003")], limit=1)
sortant = Account.search([("code", "=", "521004")], limit=1)
banque = env["account.journal"].search([("type", "=", "bank"), ("company_id", "=", company.id)], limit=1)  # noqa: F821
caisse = env["account.journal"].create({"name": "Espèces", "type": "cash", "code": "CSH1"})  # noqa: F821
for journal in banque:
    journal.inbound_payment_method_line_ids.payment_account_id = entrant
    journal.outbound_payment_method_line_ids.payment_account_id = sortant


def client(name, **values):
    return Partner.create({"name": name, "is_company": True, "city": "Abidjan", "country_id": ci.id, **values})


def facture(partner, montant_ht, libelle, jour, **values):
    move = Move.create(
        {
            "move_type": "out_invoice",
            "partner_id": partner.id,
            "invoice_date": jour,
            "invoice_line_ids": [(0, 0, {"product_id": article.id, "name": libelle, "price_unit": montant_ht})],
            **values,
        }
    )
    move.action_post()
    return move


def versement(partner, montant, memo, jour, journal=None):
    payment = Payment.create(
        {
            "payment_type": "inbound",
            "partner_type": "customer",
            "partner_id": partner.id,
            "amount": montant,
            "date": jour,
            "memo": memo,
            "journal_id": (journal or caisse).id,
        }
    )
    payment.action_post()
    return payment


article = env["product.product"].create(  # noqa: F821
    {"name": "Menuiserie sur mesure", "type": "service", "list_price": 100000, "invoice_policy": "order"}
)
assi = client("Assi Yapo", is_company=False)
filaos = client("Résidence Les Filaos")
ebrie = client("Hôtel Ébrié")

facture(assi, 200000, "Porte isoplane posée", date(2026, 11, 18))


def commande(partner, montant, libelle):
    order = env["sale.order"].create(  # noqa: F821
        {
            "partner_id": partner.id,
            "order_line": [(0, 0, {"product_id": article.id, "name": libelle, "price_unit": montant})],
        }
    )
    order.action_confirm()
    return order


commande(filaos, 2000000, "Placards et portes, 8 logements")

# Hôtel Ébrié : acompte de 50 % facturé et payé par la banque, puis commande abandonnée.
hotel = commande(ebrie, 1000000, "Comptoir de réception")
env["sale.advance.payment.inv"].create(  # noqa: F821
    {"advance_payment_method": "percentage", "amount": 50, "sale_order_ids": [(6, 0, hotel.ids)]}
).create_invoices()
acompte = hotel.invoice_ids
acompte.action_post()
env["account.payment.register"].with_context(  # noqa: F821
    active_model="account.move", active_ids=acompte.ids
).create({"journal_id": banque.id}).action_create_payments()
env.cr.commit()  # noqa: F821
