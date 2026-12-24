# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
from datetime import date

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Pompes & Forages du Banco",
        "street": "Zone industrielle de Yopougon",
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



Users = env["res.users"].with_context(no_reset_password=True)  # noqa: F821
groupes = [env.ref("base.group_user").id, env.ref("sales_team.group_sale_salesman").id]  # noqa: F821
adama, clarisse, yves = [
    Users.create({"name": name, "login": login, "group_ids": [(6, 0, groupes)]})
    for name, login in (
        ("Adama Sangaré", "adama.sangare"),
        ("Clarisse N'Dri", "clarisse.ndri"),
        ("Yves Tano", "yves.tano"),
    )
]

Product = env["product.product"]  # noqa: F821
article, kit = Product.create(
    [
        {"name": "Pompe immergée", "type": "consu", "list_price": 1000000},
        {"name": "Kit solaire", "type": "consu", "list_price": 150000},
    ]
)
mairie = client("Mairie de Songon")
ferme = client("Ferme de Dabou")
facture(mairie, 2500000, "Pompe et pose", date(2026, 11, 5), invoice_user_id=adama.id)
facture(ferme, 1500000, "Pompe immergée 4 pouces", date(2026, 11, 19), invoice_user_id=adama.id)
facture(ferme, 4000000, "Forage complet", date(2026, 11, 12), invoice_user_id=clarisse.id)
facture(mairie, 900000, "Pompe de surface", date(2026, 11, 24), invoice_user_id=yves.id)
kits = Move.create(
    {
        "move_type": "out_invoice",
        "partner_id": ferme.id,
        "invoice_date": date(2026, 11, 26),
        "invoice_user_id": yves.id,
        "invoice_line_ids": [(0, 0, {"product_id": kit.id, "quantity": 12, "price_unit": 150000})],
    }
)
kits.action_post()

# Brouillon du prédécesseur : taux de réalisation laissé à 5 % et objectifs à zéro.
env["sale.commission.plan"].create(  # noqa: F821
    {
        "name": "Objectif Clarisse",
        "type": "target",
        "user_type": "person",
        "periodicity": "month",
        "date_from": date(2026, 1, 1),
        "date_to": date(2026, 12, 31),
        "commission_amount": 100000,
        "achievement_ids": [(0, 0, {"type": "amount_invoiced", "rate": 0.05})],
        "user_ids": [(0, 0, {"user_id": clarisse.id})],
    }
)
env.cr.commit()  # noqa: F821
