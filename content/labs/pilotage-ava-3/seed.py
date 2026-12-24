# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives et calculées, donc toujours identiques. Les défauts volontaires sont décrits
# dans check.py.
from datetime import date, datetime

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Groupe Quatre Vents Énergie", "street": "Rue des Majorettes", "city": "Abidjan",
               "country_id": ci.id})  # fmt: skip
# Plan comptable ivoirien SYSCOHADA (XOF, TVA 18 %), avant toute écriture.
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Partner = env["res.partner"].with_context(tracking_disable=True)  # noqa: F821
Order = env["sale.order"].with_context(tracking_disable=True)  # noqa: F821
Move = env["account.move"].with_context(tracking_disable=True)  # noqa: F821

entrant = env["account.account"].search([("code", "=", "521003")], limit=1)  # noqa: F821
banque = env["account.journal"].search([("type", "=", "bank"), ("company_id", "=", company.id)], limit=1)  # noqa: F821
banque.inbound_payment_method_line_ids.payment_account_id = entrant

# --- Les responsables du groupe : tous peuvent recevoir une action du plan.
groupes = [env.ref("base.group_user").id, env.ref("sales_team.group_sale_salesman_all_leads").id,  # noqa: F821
           env.ref("project.group_project_user").id]  # fmt: skip  # noqa: F821
for nom, login, fonction in (
    ("Aminata Doukouré", "aminata.doukoure", "Directrice générale"),
    ("Firmin Lohourignon", "firmin.lohourignon", "Responsable du négoce"),
    ("Sylvain Tchimou", "sylvain.tchimou", "Chef de l'atelier"),
    ("Nathalie Essoh", "nathalie.essoh", "Directrice financière"),
    ("Yacouba Sidibé", "yacouba.sidibe", "Responsable des services"),
):
    utilisateur = env["res.users"].with_context(no_reset_password=True).create(  # noqa: F821
        {"name": nom, "login": login, "email": f"{login}@example.com", "group_ids": [(6, 0, groupes)]}
    )
    utilisateur.partner_id.function = fonction

# --- Trois activités, suivies par trois équipes commerciales.
equipes = {
    nom: env["crm.team"].create({"name": nom, "company_id": company.id})  # noqa: F821
    for nom in ("Négoce", "Atelier", "Services")
}
familles = {
    nom: env["product.category"].create({"name": nom})  # noqa: F821
    for nom in ("Câbles et cuivre", "Appareillage", "Éclairage", "Tableaux électriques", "Installation", "Maintenance")
}
# Référence : nom, famille, prix de vente, coût du 2e trimestre, coût à partir du 1er juillet.
ARTICLES = {
    "CAB-25": ("Câble 3G2,5, couronne de 100 m", "Câbles et cuivre", 45000, 33000, 40500),
    "CAB-60": ("Câble 5G6, couronne de 50 m", "Câbles et cuivre", 120000, 88000, 108000),
    "CUI-10": ("Barre de cuivre, lot de 10", "Câbles et cuivre", 80000, 60000, 73500),
    "APP-DJ": ("Disjoncteur différentiel", "Appareillage", 12000, 8400, 8400),
    "APP-CO": ("Coffret 13 modules", "Appareillage", 35000, 25000, 25000),
    "ECL-PR": ("Projecteur 50 W", "Éclairage", 28000, 19000, 19000),
    "ECL-RE": ("Réglette 120 cm", "Éclairage", 9000, 6200, 6200),
    "TAB-24": ("Tableau 24 modules câblé", "Tableaux électriques", 260000, 182000, 182000),
    "TAB-AR": ("Armoire de distribution", "Tableaux électriques", 900000, 640000, 640000),
    "SER-IN": ("Journée d'installation", "Installation", 150000, 95000, 95000),
    "SER-MA": ("Visite de maintenance", "Maintenance", 75000, 45000, 45000),
}
articles = {}
for ref, (nom, famille, prix, cout, _nouveau) in ARTICLES.items():
    articles[ref] = env["product.product"].create(  # noqa: F821
        {
            "name": nom,
            "default_code": ref,
            "type": "service" if ref.startswith("SER") else "consu",
            "categ_id": familles[famille].id,
            "list_price": prix,
            "standard_price": cout,
            "invoice_policy": "order",
            "purchase_method": "purchase",
        }
    )

clients = Partner.create(
    [
        {"name": nom, "is_company": True, "city": ville, "country_id": ci.id}
        for nom, ville in (
            ("Électricité Générale du Lac", "Abidjan"), ("Hôtel Les Filaos", "Grand-Bassam"),
            ("Résidences Akwa Palm", "Abidjan"), ("Clinique Les Orchidées", "Abidjan"),
            ("Ateliers Navals Réunis", "San-Pédro"), ("Groupe Scolaire Les Lauriers", "Bouaké"),
            ("Scierie du Bandama", "Tiassalé"), ("Froid et Conserves", "Abidjan"),
            ("Entreprise Kablan Travaux", "Yamoussoukro"), ("Station Les Trois Palmiers", "Daloa"),
            ("Centre Commercial Les Alizés", "Abidjan"), ("Minoterie du Sud", "Abidjan"),
            ("Bureau d'Études Lumen", "Abidjan"), ("Immobilière des Rosiers", "Abidjan"),
        )
    ]
)  # fmt: skip
essai = Partner.create({"name": "CLIENT TEST (formation)", "is_company": True, "country_id": ci.id})

# --- Commandes confirmées, d'avril à septembre 2026 : 32 de négoce, 8 d'atelier et 12 de services par mois.
NEGOCE = ("CAB-25", "APP-DJ", "CAB-60", "ECL-PR", "CUI-10", "APP-CO", "ECL-RE")
QUANTITES = {"CAB-25": 6, "CAB-60": 4, "CUI-10": 5, "APP-DJ": 10, "APP-CO": 4, "ECL-PR": 5, "ECL-RE": 12,
             "TAB-24": 1, "TAB-AR": 1, "SER-IN": 2, "SER-MA": 2}  # fmt: skip
valeurs, dates = [], []


def ligne(ref, quantite, trimestre, remise=0, cout=None):
    prix = ARTICLES[ref][2]
    cout = cout or ARTICLES[ref][3 if trimestre == 2 else 4]
    return (0, 0, {"product_id": articles[ref].id, "product_uom_qty": quantite, "price_unit": prix,
                   "discount": remise, "purchase_price": cout})  # fmt: skip


def ajouter(numero, client, equipe, jour, lignes):
    valeurs.append(
        {"partner_id": client.id, "client_order_ref": numero, "team_id": equipe.id if equipe else False,
         "user_id": False, "order_line": lignes}  # fmt: skip
    )
    dates.append(jour)


rang = 0
for mois in range(4, 10):
    trimestre = 2 if mois < 7 else 3
    for k in range(32):
        a, b = NEGOCE[(k + mois) % 7], NEGOCE[(k + mois + 2) % 7]
        lignes = [ligne(r, QUANTITES[r] + (rang * 5 + p * 3 + mois) % 5, trimestre) for p, r in enumerate((a, b))]
        ajouter(f"BC-{rang + 1001}", clients[rang * 3 % 14], equipes["Négoce"],
                datetime(2026, mois, 1 + k % 28, 9 + k % 8, 0), lignes)  # fmt: skip
        rang += 1
    for k in range(8):
        # Moins d'armoires au 3e trimestre : l'atelier vend moins, mais au même taux de marge.
        ref = "TAB-AR" if k % (4 if trimestre == 2 else 8) == 0 else "TAB-24"
        ajouter(f"BC-{rang + 1001}", clients[rang * 3 % 14], equipes["Atelier"],
                datetime(2026, mois, 2 + 3 * k, 10, 0),
                [ligne(ref, QUANTITES[ref] + (k + mois) % 2, trimestre)])  # fmt: skip
        rang += 1
    for k in range(12):
        ref = ("SER-IN", "SER-MA")[k % 2]
        # Une remise de 4 % sur les installations du 3e trimestre : visible, mais de faible effet.
        remise = 4 if trimestre == 3 and ref == "SER-IN" else 0
        ajouter(f"BC-{rang + 1001}", clients[rang * 3 % 14], equipes["Services"],
                datetime(2026, mois, 1 + 2 * k, 15, 0),
                [ligne(ref, QUANTITES[ref] + (k + mois) % 3, trimestre, remise)])  # fmt: skip
        rang += 1

# --- Défauts volontaires.
par_ref = {v["client_order_ref"]: i for i, v in enumerate(valeurs)}
SANS_EQUIPE = (1009, 1044, 1071, 1090, 1123, 1160, 1188, 1201, 1246, 1277, 1290, 1305)
for numero in SANS_EQUIPE:
    valeurs[par_ref[f"BC-{numero}"]]["team_id"] = False
# Coût tapé avec un zéro de trop sur quatre tableaux de l'atelier, tous au 3e trimestre.
fautes = [i for i, v in enumerate(valeurs) if dates[i].month >= 7 and v["order_line"][0][2]["product_id"]
          == articles["TAB-24"].id][3:15:3]  # fmt: skip
for i in fautes:
    valeurs[i]["order_line"][0][2]["purchase_price"] = 1820000
# Commandes saisies deux fois (même référence client), une au 2e trimestre et six au 3e.
for numero in (1080, 1165, 1192, 1210, 1236, 1262, 1301):
    i = par_ref[f"BC-{numero}"]
    copie = [(0, 0, dict(x[2])) for x in valeurs[i]["order_line"]]
    valeurs.append({**valeurs[i], "order_line": copie})
    dates.append(dates[i].replace(hour=18))
# Commandes de formation, jamais annulées.
for jour, ref, quantite in ((datetime(2026, 5, 20, 11), "TAB-AR", 3), (datetime(2026, 7, 9, 11), "CAB-60", 60),
                            (datetime(2026, 8, 27, 11), "SER-IN", 40)):  # fmt: skip
    ajouter("ESSAI", essai, equipes["Négoce"], jour, [ligne(ref, quantite, 2 if jour.month < 7 else 3)])

ordre = sorted(range(len(valeurs)), key=lambda i: dates[i])
commandes = Order.create([valeurs[i] for i in ordre])
# Odoo choisit une équipe par défaut quand elle manque : on remet le vide voulu.
for commande, i in zip(commandes, ordre, strict=True):
    if not valeurs[i]["team_id"]:
        commande.team_id = False
commandes.action_confirm()
for commande, i in zip(commandes, ordre, strict=True):
    commande.date_order = dates[i]

# --- Achats : un seul fournisseur de cuivre, qui augmente ses prix au 1er juillet 2026.
cuivre, appareils, tolerie, golfe = Partner.create(
    [
        {"name": nom, "is_company": True, "country_id": ci.id, "city": "Abidjan"}
        for nom in ("Métaux du Levant", "Appareillage Import CI", "Tôlerie Moderne", "Tréfileries du Golfe")
    ]
)


def achat(fournisseur, jour, lignes, confirmer=True, **extra):
    order = env["purchase.order"].create(  # noqa: F821
        {
            "partner_id": fournisseur.id,
            "date_order": jour,
            **extra,
            "order_line": [
                (0, 0, {"product_id": articles[ref].id, "product_qty": quantite, "price_unit": prix})
                for ref, quantite, prix in lignes
            ],
        }
    )
    if confirmer:
        order.button_confirm()
        order.write({"date_order": jour, "date_approve": jour})
    return order


for mois in range(4, 10):
    colonne = 3 if mois < 7 else 4
    achat(cuivre, datetime(2026, mois, 1, 9), [(r, q, ARTICLES[r][colonne]) for r, q in
          (("CAB-25", 120), ("CAB-60", 90), ("CUI-10", 100))])  # fmt: skip
    achat(appareils, datetime(2026, mois, 3, 9), [(r, q, ARTICLES[r][3]) for r, q in
          (("APP-DJ", 180), ("APP-CO", 90), ("ECL-PR", 100), ("ECL-RE", 200))])  # fmt: skip
    achat(tolerie, datetime(2026, mois, 5, 9), [("APP-CO", 20, 25000)])
# Offre reçue d'un second fournisseur, jamais présentée à la direction.
DEVIS = {"CAB-25": 35000, "CAB-60": 93000, "CUI-10": 64000}
devis = achat(golfe, datetime(2026, 9, 22, 9), [(r, 100, p) for r, p in DEVIS.items()], confirmer=False,
              partner_ref="Offre TG-219, valable jusqu'au 31/12/2026, livraison en 21 jours")  # fmt: skip
for ref, article in articles.items():
    article.standard_price = ARTICLES[ref][4]


# --- Factures des clients à terme : échues ou non au 30 septembre, dont trois payées en octobre.
def facture(client, montant, jour, echeance):
    move = Move.create(
        {
            "move_type": "out_invoice",
            "partner_id": clients[client].id,
            "invoice_date": jour,
            "invoice_date_due": echeance,
            "invoice_payment_term_id": False,
            "invoice_line_ids": [
                (0, 0, {"product_id": articles["SER-IN"].id, "name": "Situation de travaux", "quantity": 1,
                        "price_unit": montant})
            ],
        }
    )  # fmt: skip
    move.action_post()
    return move


def payer(move, jour, montant=None):
    env["account.payment.register"].with_context(  # noqa: F821
        active_model="account.move", active_ids=move.ids
    ).create(
        {"journal_id": banque.id, "payment_date": jour, "amount": montant or move.amount_total}
    ).action_create_payments()


facture(0, 1500000, date(2026, 5, 12), date(2026, 6, 11))
facture(4, 2400000, date(2026, 6, 20), date(2026, 7, 20))
facture(4, 900000, date(2026, 7, 15), date(2026, 8, 14))
facture(8, 1200000, date(2026, 8, 10), date(2026, 9, 9))
payer(facture(6, 2000000, date(2026, 7, 6), date(2026, 8, 5)), date(2026, 9, 2), 1360000)
for client, montant, jour, echeance, paye in (
    (2, 800000, date(2026, 7, 28), date(2026, 8, 27), date(2026, 10, 6)),
    (10, 1100000, date(2026, 8, 18), date(2026, 9, 17), date(2026, 10, 12)),
    (11, 650000, date(2026, 8, 24), date(2026, 9, 23), date(2026, 10, 20)),
    (1, 1750000, date(2026, 6, 3), date(2026, 7, 3), date(2026, 7, 1)),
    (5, 980000, date(2026, 7, 2), date(2026, 8, 1), date(2026, 8, 4)),
    (9, 1300000, date(2026, 8, 5), date(2026, 9, 4), date(2026, 9, 3)),
):
    payer(facture(client, montant, jour, echeance), paye)
facture(3, 1400000, date(2026, 9, 14), date(2026, 10, 14))
facture(7, 2200000, date(2026, 9, 21), date(2026, 10, 21))
facture(12, 700000, date(2026, 9, 25), date(2026, 10, 25))
env.cr.commit()  # noqa: F821
