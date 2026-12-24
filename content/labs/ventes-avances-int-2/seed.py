# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
from datetime import date

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Équipements Médicaux du Golf",
        "street": "Riviera Golf",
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



entrant = Account.search([("code", "=", "521003")], limit=1)
banque = env["account.journal"].search([("type", "=", "bank"), ("company_id", "=", company.id)], limit=1)  # noqa: F821
banque.inbound_payment_method_line_ids.payment_account_id = entrant


def encaisse(move, montant, jour):
    env["account.payment.register"].with_context(  # noqa: F821
        active_model="account.move", active_ids=move.ids
    ).create({"journal_id": banque.id, "amount": montant, "payment_date": jour}).action_create_payments()


Users = env["res.users"].with_context(no_reset_password=True)  # noqa: F821
groupes = [env.ref("base.group_user").id, env.ref("sales_team.group_sale_salesman").id]  # noqa: F821
nadia, serge = [
    Users.create({"name": name, "login": login, "group_ids": [(6, 0, groupes)]})
    for name, login in (("Nadia Touré", "nadia.toure"), ("Serge Aboa", "serge.aboa"))
]
article = env["product.product"].create(  # noqa: F821
    {"name": "Matériel médical", "type": "consu", "list_price": 1000000}
)
clinique = client("Clinique Sainte-Rita")
centre = client("Centre de santé de Bonoua")

# Nadia : une facture payée, une payée à moitié, une impayée, une annulée par un avoir.
payee = facture(clinique, 1000000, "Lits médicalisés", date(2026, 11, 3), invoice_user_id=nadia.id)
encaisse(payee, 1180000, date(2026, 11, 10))
moitie = facture(centre, 1000000, "Table d'examen", date(2026, 11, 5), invoice_user_id=nadia.id)
encaisse(moitie, 590000, date(2026, 11, 20))
facture(clinique, 6000000, "Échographe", date(2026, 11, 6), invoice_user_id=nadia.id)
annulee = facture(centre, 500000, "Fauteuils (commande annulée)", date(2026, 11, 9), invoice_user_id=nadia.id)
annulee._reverse_moves(
    [{"invoice_date": date(2026, 11, 13), "date": date(2026, 11, 13), "invoice_user_id": nadia.id}], cancel=True
)

# Serge : facture de novembre, payée en décembre.
tardive = facture(clinique, 2000000, "Autoclave", date(2026, 11, 15), invoice_user_id=serge.id)
encaisse(tardive, 2360000, date(2026, 12, 5))

# Plan natif déjà en service : il doit continuer à donner les mêmes montants.
env["sale.commission.plan"].create(  # noqa: F821
    {
        "name": "Facturé 3 %",
        "type": "achieve",
        "user_type": "person",
        "periodicity": "month",
        "date_from": date(2026, 1, 1),
        "date_to": date(2026, 12, 31),
        "achievement_ids": [(0, 0, {"type": "amount_invoiced", "rate": 0.03})],
        "user_ids": [(0, 0, {"user_id": nadia.id}), (0, 0, {"user_id": serge.id})],
    }
).action_approve()
env.cr.commit()  # noqa: F821
