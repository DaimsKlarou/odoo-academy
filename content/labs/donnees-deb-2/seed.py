# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Les quantités sont calculées, donc toujours identiques.
from datetime import date, datetime

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Grossiste Fraîcheur d'Attoban", "street": "Rue L125", "city": "Abidjan", "country_id": ci.id})
# Plan comptable ivoirien SYSCOHADA (XOF, TVA 18 %), avant toute écriture.
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Partner = env["res.partner"]  # noqa: F821
Order = env["sale.order"]  # noqa: F821
Move = env["account.move"]  # noqa: F821

entrant = env["account.account"].search([("code", "=", "521003")], limit=1)  # noqa: F821
banque = env["account.journal"].search([("type", "=", "bank"), ("company_id", "=", company.id)], limit=1)  # noqa: F821
banque.inbound_payment_method_line_ids.payment_account_id = entrant

vendeurs = env["res.users"].with_context(no_reset_password=True).create(  # noqa: F821
    [
        {
            "name": nom,
            "login": login,
            "email": f"{login}@example.com",
            "group_ids": [(4, env.ref("sales_team.group_sale_salesman_all_leads").id)],  # noqa: F821
        }
        for nom, login in (
            ("Clarisse Yoboué", "clarisse.yoboue"),
            ("Moussa Cissé", "moussa.cisse"),
            ("Prisca Loukou", "prisca.loukou"),
        )
    ]
)
Partner.create({"name": "Olivier Séry", "function": "Directeur", "city": "Abidjan", "country_id": ci.id})

familles = {
    nom: env["product.category"].create({"name": nom})  # noqa: F821
    for nom in ("Eaux", "Jus", "Sodas", "Boissons maltées", "Sirops")
}
ARTICLES = [
    ("Eau plate 1,5 L, pack de 6", "Eaux", 1800),
    ("Eau plate 0,5 L, pack de 12", "Eaux", 2100),
    ("Eau gazeuse 1 L, pack de 6", "Eaux", 3000),
    ("Jus d'ananas 1 L, carton de 12", "Jus", 9600),
    ("Jus de bissap 33 cl, carton de 24", "Jus", 10800),
    ("Jus de gingembre 33 cl, carton de 24", "Jus", 11400),
    ("Soda orange 33 cl, casier de 24", "Sodas", 7200),
    ("Soda citron 33 cl, casier de 24", "Sodas", 7200),
    ("Cola 1,5 L, pack de 6", "Sodas", 5400),
    ("Boisson maltée 33 cl, casier de 24", "Boissons maltées", 9000),
    ("Boisson maltée 60 cl, casier de 12", "Boissons maltées", 8400),
    ("Sirop de menthe 70 cl, carton de 6", "Sirops", 9900),
]
articles = env["product.product"].create(  # noqa: F821
    [
        {
            "name": nom,
            "type": "consu",
            "categ_id": familles[famille].id,
            "list_price": prix,
            "standard_price": round(prix * 0.8),
            "invoice_policy": "order",
            "purchase_method": "purchase",
        }
        for nom, famille, prix in ARTICLES
    ]
)
clients = Partner.create(
    [
        {"name": nom, "is_company": True, "city": ville, "country_id": ci.id}
        for nom, ville in (
            ("Buvette du Lycée", "Abidjan"),
            ("Dépôt Akouédo", "Abidjan"),
            ("Hôtel Les Rôniers", "Yamoussoukro"),
            ("Kiosque Anono", "Abidjan"),
            ("Maquis Le Fromager", "Abidjan"),
            ("Restaurant La Pirogue", "Grand-Bassam"),
            ("Supérette Belle Vue", "Abidjan"),
            ("Supérette du Rond-Point", "Bouaké"),
            ("Traiteur Saveurs d'Ici", "Abidjan"),
            ("Cantine Scolaire Les Étoiles", "Abidjan"),
        )
    ]
)


def commande(rang, jour, etat="sale"):
    """Commande de trois lignes, dont le contenu ne dépend que de son rang."""
    lignes = [
        (0, 0, {"product_id": articles[(rang * 5 + j * 4) % 12].id, "product_uom_qty": 10 + (rang * 7 + j * 13) % 45})
        for j in range(3)
    ]
    order = Order.create(
        {"partner_id": clients[(rang * 3 + rang // 10) % 10].id, "user_id": vendeurs[rang % 3].id, "order_line": lignes}
    )
    if etat == "sale":
        order.action_confirm()
    elif etat == "sent":
        order.action_quotation_sent()
    elif etat == "cancel":
        order._action_cancel()
    order.date_order = jour
    return order


# Commandes confirmées : août (hors période), septembre, octobre, novembre, puis décembre (hors période).
rang = 0
for mois, nombre in ((8, 6), (9, 16), (10, 18), (11, 22), (12, 5)):
    for k in range(nombre):
        commande(rang, datetime(2026, mois, 1 + k, 12, 0))
        rang += 1
# Devis envoyés, brouillons et annulations : à compter ou à écarter selon la question.
for mois, etat, nombre in (
    (9, "sent", 3), (10, "sent", 7), (10, "draft", 4), (10, "cancel", 3), (11, "sent", 5), (11, "cancel", 4),
):  # fmt: skip
    for k in range(nombre):
        commande(rang, datetime(2026, mois, 3 + 3 * k, 12, 0), etat)
        rang += 1


def facture(client, montant, jour, echeance, genre="out_invoice", comptabiliser=True):
    move = Move.create(
        {
            "move_type": genre,
            "partner_id": clients[client].id,
            "invoice_date": jour,
            "invoice_date_due": echeance,
            "invoice_payment_term_id": False,
            "invoice_line_ids": [(0, 0, {"product_id": articles[client].id, "quantity": 1, "price_unit": montant})],
        }
    )
    if comptabiliser:
        move.action_post()
    return move


def payer(move, montant=None):
    valeurs = {"journal_id": banque.id, "payment_date": date(2026, 11, 25)}
    if montant:
        valeurs["amount"] = montant
    env["account.payment.register"].with_context(  # noqa: F821
        active_model="account.move", active_ids=move.ids
    ).create(valeurs).action_create_payments()


# Échues au 30 novembre et ouvertes (dont une payée en partie et une échue le jour même).
facture(0, 250000, date(2026, 9, 10), date(2026, 10, 10))
facture(4, 400000, date(2026, 9, 25), date(2026, 10, 25))
facture(4, 150000, date(2026, 10, 12), date(2026, 11, 11))
facture(7, 320000, date(2026, 10, 31), date(2026, 11, 30))
payer(facture(5, 500000, date(2026, 10, 5), date(2026, 11, 4)), 290000)
# À écarter : soldée, pas encore échue, brouillon, avoir.
payer(facture(2, 600000, date(2026, 10, 2), date(2026, 11, 1)))
facture(6, 275000, date(2026, 11, 14), date(2026, 12, 14))
facture(1, 180000, date(2026, 11, 20), date(2026, 12, 20))
facture(8, 220000, date(2026, 10, 15), date(2026, 11, 14), comptabiliser=False)
facture(3, 90000, date(2026, 10, 20), date(2026, 10, 20), genre="out_refund")

fournisseurs = Partner.create(
    [
        {"name": nom, "is_company": True, "city": "Abidjan", "country_id": ci.id}
        for nom in ("Embouteilleur du Sud", "Jus Tropicaux Réunis", "Sirops et Arômes", "Verrerie Lagunaire")
    ]
)


def quantite(rang, j):
    return 100 + (rang * 37 + j * 20) % 150


def achat(rang, commande_le, confirme_le=None):
    order = env["purchase.order"].create(  # noqa: F821
        {
            "partner_id": fournisseurs[(rang * 3) % 4].id,
            "date_order": commande_le,
            "order_line": [
                (0, 0, {"product_id": articles[(rang * 5 + j) % 12].id, "product_qty": quantite(rang, j)})
                for j in range(2)
            ],
        }
    )
    for ligne in order.order_line:
        ligne.price_unit = round(ligne.product_id.list_price * 0.8)
    if confirme_le:
        order.button_confirm()
        order.write({"date_order": commande_le, "date_approve": confirme_le})
    return order


for k in range(4):
    achat(k, datetime(2026, 10, 4 + k, 12, 0), datetime(2026, 10, 6 + k, 12, 0))
for k in range(9):
    achat(4 + k, datetime(2026, 11, 3 + 2 * k, 12, 0), datetime(2026, 11, 5 + 2 * k, 12, 0))
# Demandés fin octobre, confirmés en novembre ; demandés fin novembre, confirmés en décembre ; jamais confirmés.
achat(13, datetime(2026, 10, 29, 12, 0), datetime(2026, 11, 3, 12, 0))
achat(14, datetime(2026, 11, 27, 12, 0), datetime(2026, 12, 2, 12, 0))
achat(15, datetime(2026, 11, 12, 12, 0))
achat(16, datetime(2026, 11, 19, 12, 0))
env.cr.commit()  # noqa: F821
