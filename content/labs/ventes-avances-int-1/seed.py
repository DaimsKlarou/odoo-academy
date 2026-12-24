# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
from datetime import date

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Froid Industriel de Vridi",
        "street": "Boulevard de Vridi",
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
for journal in (caisse, banque):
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
    {"name": "Installation frigorifique", "type": "service", "list_price": 500000}
)
poissonnerie = client("Poissonnerie du Port")
clinique = client("Clinique du Lac")
maquis = client("Maquis Chez Tantie")
boucherie = client("Boucherie Centrale")
superette = client("Supérette Oasis")

# Avance jamais utilisée : solde nul, mais la facture reste ouverte et part en relance.
versement(poissonnerie, 1180000, "Avance vitrine réfrigérée", date(2026, 9, 14), banque)
facture(poissonnerie, 1000000, "Vitrine réfrigérée 3 m", date(2026, 10, 6))

facture(clinique, 750000, "Entretien annuel (contesté par le client)", date(2026, 10, 12))
facture(clinique, 750000, "Chambre froide n° 2", date(2026, 11, 17))
versement(clinique, 885000, "Avance chambre froide n° 2", date(2026, 9, 30), banque)

versement(maquis, 400000, "Avance congélateur", date(2026, 11, 3))
versement(boucherie, 250000, "Avance scie à os, reçu 77", date(2026, 11, 20))

# Un avoir non utilisé : c'est aussi un crédit, mais pas une avance.
avoir = Move.create(
    {
        "move_type": "out_refund",
        "partner_id": superette.id,
        "invoice_date": date(2026, 11, 10),
        "invoice_line_ids": [(0, 0, {"product_id": article.id, "name": "Remise accordée", "price_unit": 100000})],
    }
)
avoir.action_post()
env.cr.commit()  # noqa: F821
