# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
from datetime import date

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Groupelec Abobo",
        "street": "Route d'Akeikoi",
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
    {"name": "Groupe électrogène", "type": "consu", "list_price": 850000}
)
client("Kouamé Brou", is_company=False, phone="+225 07 00 00 02 14")
abobo = client("Traoré Moussa", is_company=False, street="Abobo Gare", phone="+225 07 00 00 01 01")
client("Traoré Moussa", is_company=False, street="Anyama Centre", phone="+225 05 00 00 02 02")
fofana = client("Awa Fofana", is_company=False, street="Abobo Baoulé")
aka = client("Solange Aka", is_company=False, street="Abobo PK 18")
maquis = client("Maquis Le Rendez-vous", street="Abobo Samaké")

versement(abobo, 200000, "Avance, reçu 209", date(2026, 11, 9))
versement(fofana, 150000, "Avance, reçu 211", date(2026, 11, 12))
versement(fofana, 150000, "Avance, reçu 211", date(2026, 11, 12))
versement(maquis, 400000, "Avance, reçu 205", date(2026, 11, 4))

# Mme Aka : 700 000 versés, 413 000 déjà utilisés, 59 000 non réglés. Avance disponible : 287 000 FCFA.
avances = versement(aka, 500000, "Avance, reçu 187", date(2026, 10, 2))
avances |= versement(aka, 200000, "Avance, reçu 198", date(2026, 10, 19))
payees = facture(aka, 200000, "Révision du groupe", date(2026, 10, 21))
payees |= facture(aka, 150000, "Inverseur de source", date(2026, 10, 28))
facture(aka, 50000, "Déplacement du technicien", date(2026, 11, 16))
lignes = (avances.move_id | payees).line_ids.filtered(lambda x: x.account_id.account_type == "asset_receivable")
lignes.reconcile()
env.cr.commit()  # noqa: F821
