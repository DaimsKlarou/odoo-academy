# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Les quantités sont calculées, donc toujours identiques.
from datetime import date, datetime

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Hôtels Palétuvia", "street": "Avenue Terrasson", "city": "Abidjan", "country_id": ci.id})
# Plan comptable ivoirien SYSCOHADA (XOF, TVA 18 %), avant toute écriture.
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Partner = env["res.partner"]  # noqa: F821
Order = env["sale.order"]  # noqa: F821
Move = env["account.move"]  # noqa: F821
Account = env["account.account"]  # noqa: F821

entrant = Account.search([("code", "=", "521003")], limit=1)
banque = env["account.journal"].search([("type", "=", "bank"), ("company_id", "=", company.id)], limit=1)  # noqa: F821
banque.inbound_payment_method_line_ids.payment_account_id = entrant

# Comptabilité analytique visible pour tous les utilisateurs internes : un compte par hôtel.
env.ref("base.group_user").write({"implied_ids": [(4, env.ref("analytic.group_analytic_accounting").id)]})  # noqa: F821
HOTELS = ("Palétuvia Plateau", "Palétuvia Assinie", "Palétuvia Yamoussoukro")
equipes = [env["crm.team"].create({"name": nom, "company_id": company.id}) for nom in HOTELS]  # noqa: F821
plan = env["account.analytic.plan"].create({"name": "Hôtels"})  # noqa: F821
analytiques = [
    env["account.analytic.account"].create({"name": nom, "plan_id": plan.id}) for nom in HOTELS  # noqa: F821
]

env["res.users"].with_context(no_reset_password=True).create(  # noqa: F821
    {
        "name": "Armand Kragbé",
        "login": "a.kragbe",
        "email": "a.kragbe@example.com",
        "group_ids": [
            (4, env.ref("sales_team.group_sale_manager").id),  # noqa: F821
            (4, env.ref("account.group_account_readonly").id),  # noqa: F821
        ],
    }
)

familles = {
    nom: env["product.category"].create({"name": nom})  # noqa: F821
    for nom in ("Hébergement", "Restauration", "Séminaires")
}
articles = {
    nom: env["product.product"].create(  # noqa: F821
        {
            "name": nom,
            "type": "service",
            "categ_id": familles[famille].id,
            "list_price": prix,
            "invoice_policy": "order",
        }
    )
    for nom, famille, prix in (
        ("Nuitée vendue", "Hébergement", 45000),
        ("Nuitée offerte", "Hébergement", 0),
        ("Petit déjeuner", "Restauration", 5000),
        ("Dîner", "Restauration", 12000),
        ("Salle de séminaire, journée", "Séminaires", 150000),
    )
}
sources = {
    nom: env["utm.source"].create({"name": nom})  # noqa: F821
    for nom in ("Réservation directe", "Agence en ligne", "Agence de voyages")
}
clients = Partner.create(
    [
        {"name": nom, "is_company": societe, "city": ville, "country_id": ci.id}
        for nom, societe, ville in (
            ("Cabinet Conseil Ébrié", True, "Abidjan"),
            ("Famille Toualy", False, "Abidjan"),
            ("Coopérative Agricole du Haut-Bandama", True, "Bouaké"),
            ("Mme Clémence Gbagbi", False, "Grand-Bassam"),
            ("Bureau d'Études Savane", True, "Korhogo"),
            ("M. Désiré Zadi", False, "Gagnoa"),
            ("Association des Archivistes", True, "Abidjan"),
            ("Transport Express des Lacs", True, "Yamoussoukro"),
            ("Famille Ouégnin", False, "Abidjan"),
            ("Chorale Voix du Littoral", True, "San-Pédro"),
        )
    ]
)

# Prix d'une nuitée par hôtel (hors taxes), du plus courant au plus négocié.
PRIX = ((48000, 46000, 45000), (49000, 47000, 45000), (36000, 35000, 33000))
dossier = 400


def sejour(hotel, nuits, jour, directe, rang, etat="sale", offertes=0, client=None, reference=None):
    """Un dossier par séjour ; la date de la commande est celle de l'arrivée."""
    global dossier
    if not reference:
        dossier += 1
        reference = f"DOS-{dossier}"
    lignes = [
        {"product_id": articles["Nuitée vendue"].id, "product_uom_qty": nuits, "price_unit": PRIX[hotel][rang % 3]}
    ]
    if offertes:
        lignes.append({"product_id": articles["Nuitée offerte"].id, "product_uom_qty": offertes, "price_unit": 0})
    if rang % 2 == 0:
        lignes.append({"product_id": articles["Petit déjeuner"].id, "product_uom_qty": nuits, "price_unit": 5000})
    if rang % 9 == 4:
        lignes.append(
            {"product_id": articles["Salle de séminaire, journée"].id, "product_uom_qty": 1, "price_unit": 150000}
        )
    canal = "Réservation directe" if directe else ("Agence en ligne" if rang % 3 else "Agence de voyages")
    order = Order.create(
        {
            "partner_id": (client or clients[(rang * 3 + hotel) % len(clients)]).id,
            "team_id": equipes[hotel].id,
            "source_id": sources[canal].id,
            "client_order_ref": reference,
            "order_line": [(0, 0, ligne) for ligne in lignes],
        }
    )
    if etat == "sale":
        order.action_confirm()
    elif etat == "cancel":
        order._action_cancel()
    elif etat == "sent":
        order.action_quotation_sent()
    order.date_order = jour
    return order


def remplir(hotel, mois, total, part_directe, jours, offertes=0):
    """Séjours confirmés du mois : exactement `total` nuitées vendues, dont une part réservée en direct."""
    cumul = directes = rang = 0
    while cumul < total:
        nuits = min(3 + (rang * 5 + hotel) % 8, total - cumul)
        cumul += nuits
        directe = directes + nuits <= round(cumul * part_directe)
        directes += nuits if directe else 0
        jour = datetime(2026, mois, 1 + (rang * 7 + hotel) % jours, 12, 0)
        don = 5 if offertes and rang % 6 == 1 else 0
        offertes -= don
        sejour(hotel, nuits, jour, directe, rang, offertes=don)
        rang += 1


# Octobre et décembre : hors période. Novembre : 864, 172 (plus 90 en groupes) et 468 nuitées vendues.
for hotel, nuitees in enumerate((180, 80, 110)):
    remplir(hotel, 10, nuitees, 0.5, 31)
    remplir(hotel, 12, nuitees // 2, 0.5, 20)
remplir(0, 11, 864, 0.36, 30, offertes=20)
remplir(1, 11, 172, 0.40, 30, offertes=15)
remplir(2, 11, 468, 0.53, 30, offertes=25)
# Deux vrais séjours du même groupe, le même jour, avec deux dossiers : tout est juste.
chorale = clients[9]
for reference in ("GRP-0451", "GRP-0452"):
    sejour(1, 15, datetime(2026, 11, 20, 12, 0), True, 1, client=chorale, reference=reference)
# Piège 1 : le même dossier de groupe a été saisi et confirmé deux fois.
for _ in range(2):
    sejour(1, 60, datetime(2026, 11, 13, 12, 0), True, 1, client=clients[2], reference="GRP-0447")
# Devis et annulations de novembre : à écarter.
for rang in range(14):
    hotel = rang % 3
    etat = "cancel" if rang % 2 else "sent"
    sejour(hotel, 4 + rang % 5, datetime(2026, 11, 2 + 2 * rang, 12, 0), rang % 4 == 0, rang, etat=etat)

fournisseurs = Partner.create(
    [
        {"name": nom, "is_company": True, "city": "Abidjan", "country_id": ci.id}
        for nom in ("Distribution Électrique du Sud", "Carburants du Littoral", "Eaux Urbaines Réunies")
    ]
)
COMPTES = {
    code: Account.search([("code", "=", code)], limit=1) for code in ("605100", "605200", "605300")
}


def charge(fournisseur, code, hotel, montant, jour, libelle, genre="in_invoice", affecter=True, etat="posted"):
    ligne = {"name": libelle, "quantity": 1, "price_unit": montant, "account_id": COMPTES[code].id}
    if affecter:
        ligne["analytic_distribution"] = {str(analytiques[hotel].id): 100}
    move = Move.create(
        {
            "move_type": genre,
            "partner_id": fournisseurs[fournisseur].id,
            "invoice_date": jour,
            "date": jour,
            "ref": f"{libelle} {jour:%d/%m/%Y}",
            "invoice_line_ids": [(0, 0, ligne)],
        }
    )
    if etat == "posted":
        move.action_post()
    return move


NOM = ("Plateau", "Assinie", "Yamoussoukro")
for mois, jour in ((10, 28), (11, 26), (12, 18)):
    facteur = {10: 0.9, 11: 1, 12: 0.8}[mois]
    for hotel, (courant, gasoil, eau) in enumerate(
        ((4100000, 600000, 700000), (1150000, 700000, 350000), (2100000, 500000, 450000))
    ):
        quand = date(2026, mois, jour)
        charge(0, "605200", hotel, round(courant * facteur), quand, f"Électricité, hôtel {NOM[hotel]}")
        # Piège 2 : le gasoil d'Assinie de novembre n'est affecté à aucun hôtel.
        charge(
            1, "605300", hotel, round(gasoil * facteur), quand, f"Gasoil groupe électrogène, hôtel {NOM[hotel]}",
            affecter=not (mois == 11 and hotel == 1),
        )  # fmt: skip
        charge(2, "605100", hotel, round(eau * facteur), quand, f"Eau, hôtel {NOM[hotel]}")
charge(0, "605200", 0, 200000, date(2026, 11, 27), "Avoir sur relevé de compteur, hôtel Plateau", genre="in_refund")
charge(1, "605300", 2, 480000, date(2026, 11, 28), "Gasoil, livraison refusée, hôtel Yamoussoukro", etat="draft")


def facture(client, hotel, montant, jour, echeance, genre="out_invoice", comptabiliser=True):
    move = Move.create(
        {
            "move_type": genre,
            "partner_id": clients[client].id,
            "team_id": equipes[hotel].id,
            "invoice_date": jour,
            "invoice_date_due": echeance,
            "invoice_payment_term_id": False,
            "invoice_line_ids": [
                (0, 0, {"product_id": articles["Nuitée vendue"].id, "quantity": 1, "price_unit": montant})
            ],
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


# Échues au 30 novembre 2026 et encore dues (une payée en partie, une échue le jour même).
facture(0, 0, 1200000, date(2026, 8, 20), date(2026, 9, 19))
payer(facture(4, 0, 1000000, date(2026, 9, 15), date(2026, 10, 15)), 380000)
facture(2, 1, 500000, date(2026, 10, 10), date(2026, 11, 9))
facture(7, 2, 700000, date(2026, 10, 2), date(2026, 11, 1))
facture(6, 2, 250000, date(2026, 10, 31), date(2026, 11, 30))
# À écarter : pas encore échues, soldée, brouillon, avoir non utilisé.
facture(9, 1, 1300000, date(2026, 11, 20), date(2026, 12, 20))
facture(0, 2, 900000, date(2026, 11, 22), date(2026, 12, 22))
payer(facture(6, 1, 800000, date(2026, 9, 5), date(2026, 10, 5)))
facture(4, 1, 600000, date(2026, 10, 12), date(2026, 11, 11), comptabiliser=False)
facture(7, 2, 300000, date(2026, 11, 3), date(2026, 11, 3), genre="out_refund")

ARTICLES = [
    (
        "Note stratégique 2027",
        """<p>Signée par M. Armand Kragbé, directeur général, le 1er décembre 2026.</p>
<p>Orientation 1. <b>Remplir nos chambres avant d'en construire d'autres.</b> Nous visons 65 % des chambres
vendues, chaque mois.</p>
<p>Orientation 2. <b>Ne plus brader.</b> Une nuitée vendue doit rapporter au moins 42 000 FCFA hors taxes en
moyenne.</p>
<p>Orientation 3. <b>Dépendre moins des agences.</b> La moitié des nuitées vendues, 50 %, doit venir de nos
propres réservations.</p>
<p>Orientation 4. <b>Maîtriser l'énergie.</b> Pas plus de 6 500 FCFA hors taxes d'énergie par nuitée vendue.</p>
<p>Orientation 5. <b>Encaisser à l'heure.</b> Pas plus de 3 000 000 FCFA de factures clients échues et impayées
à la fin du mois.</p>
<p>Ce que nous laissons de côté en 2027. Le chiffre d'affaires seul ne nous guide plus : il montait l'an dernier
pendant que nos résultats baissaient. La restauration n'est pas une priorité. Notre notoriété sur les réseaux
sociaux non plus. La qualité d'accueil en deviendra une quand l'enquête auprès des clients existera, en
2028.</p>
<p>Le comité de direction se réunit une fois par mois, le 5.</p>""",
    ),
    (
        "Parc de chambres",
        """<p>Palétuvia Plateau : 40 chambres.</p>
<p>Palétuvia Assinie : 24 chambres, dont 5 en travaux du 1er octobre au 31 décembre 2026. Une chambre en travaux
n'est pas disponible à la vente.</p>
<p>Palétuvia Yamoussoukro : 30 chambres.</p>""",
    ),
    (
        "Vocabulaire du groupe",
        """<p>Nuitée vendue : une chambre occupée une nuit et payée, dans un séjour confirmé. Les nuitées offertes ne
sont pas des nuitées vendues.</p>
<p>Nuitée disponible : une chambre disponible à la vente pendant une nuit.</p>
<p>Mois d'un séjour : celui de la date de la commande, qui est la date d'arrivée. Un séjour à cheval sur deux
mois fait l'objet de deux dossiers.</p>
<p>Numéro de dossier : il figure dans la référence client de la commande. Un numéro ne sert qu'une fois.</p>
<p>Hôtel : l'équipe commerciale sur les commandes et les factures clients, le compte analytique sur les charges.
Chaque charge est affectée à l'hôtel nommé sur la facture.</p>
<p>Origine d'un séjour : la source de la commande. « Réservation directe » veut dire sans agence.</p>
<p>Énergie : l'électricité et le carburant des groupes électrogènes, hors taxes, d'après les factures et les
avoirs comptabilisés du mois. L'eau n'en fait pas partie.</p>
<p>Facture échue : facture client comptabilisée, avec une échéance au plus tard le dernier jour du mois. On
retient le montant restant dû, toutes taxes comprises. Les avoirs non utilisés sont suivis à part.</p>""",
    ),
    (
        "Qui fait quoi",
        """<p>Mme Solange Adou, responsable des réservations : remplissage des chambres et relations avec les
agences.</p>
<p>M. Firmin Gbané, responsable commercial : prix et remises.</p>
<p>M. Basile Tano, responsable technique : électricité, groupes électrogènes et travaux.</p>
<p>Mme Odette Kassi, responsable du recouvrement : factures clients et relances.</p>
<p>M. Yves Lorougnon, chef de la réception : il a quitté le groupe le 31 octobre 2026.</p>""",
    ),
    (
        "Demandes des responsables",
        """<p>I01 - Taux d'occupation : part des nuitées disponibles qui ont été vendues.</p>
<p>I02 - Prix moyen d'une nuitée vendue, hors taxes.</p>
<p>I03 - Chiffre d'affaires total de l'hôtel.</p>
<p>I04 - Nombre d'abonnés sur les réseaux sociaux.</p>
<p>I05 - Part des réservations directes dans les nuitées vendues.</p>
<p>I06 - Coût de l'énergie par nuitée vendue.</p>
<p>I07 - Note de satisfaction des clients.</p>
<p>I08 - Factures clients échues et impayées en fin de mois.</p>
<p>I09 - Nombre de petits déjeuners servis.</p>
<p>I10 - Revenu par chambre disponible : ventes de nuitées, hors taxes, divisées par les nuitées
disponibles.</p>""",
    ),
]
Article = env["knowledge.article"]  # noqa: F821
racine = Article.create(
    {
        "name": "Direction générale",
        "internal_permission": "write",
        "body": "<h1>Direction générale</h1><p>Documents de référence du groupe.</p>",
    }
)
for rang, (titre, corps) in enumerate(ARTICLES):
    Article.create({"name": titre, "parent_id": racine.id, "sequence": rang, "body": f"<h1>{titre}</h1>{corps}"})
env.cr.commit()  # noqa: F821
