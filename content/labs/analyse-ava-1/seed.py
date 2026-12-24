# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Pièges voulus et calculs : voir l'en-tête de solve.py.
from datetime import datetime

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Pressoir d'Azito", "street": "Zone industrielle", "city": "Abidjan", "country_id": ci.id})
# Plan comptable ivoirien SYSCOHADA (XOF, TVA 18 %), avant toute écriture.
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Partner = env["res.partner"]  # noqa: F821
Product = env["product.product"]  # noqa: F821
Sale = env["sale.order"]  # noqa: F821
Purchase = env["purchase.order"]  # noqa: F821
Production = env["mrp.production"]  # noqa: F821
kg = env.ref("uom.product_uom_kgm")  # noqa: F821
stock = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1).lot_stock_id  # noqa: F821


def article(name, code, prix=0, cout=0, **values):
    return Product.create(
        {
            "name": name,
            "default_code": code,
            "type": "consu",
            "is_storable": True,
            "list_price": prix,
            "standard_price": cout,
            "taxes_id": [(5,)],
            "supplier_taxes_id": [(5,)],
            **values,
        }
    )


# --- Articles ---------------------------------------------------------------------------------------------------
JUS = {
    "MANGUE": article("Jus de mangue 1 L", "JUS-MAN", 1000, 560, purchase_ok=False),
    "ANANAS": article("Jus d'ananas 1 L", "JUS-ANA", 900, 560, purchase_ok=False),
    "BISSAP": article("Jus de bissap 1 L", "JUS-BIS", 700, 400, purchase_ok=False),
    "COCKTAIL": article("Cocktail tropical 50 cl", "JUS-COC", 550, 330, purchase_ok=False),
}
matiere = {"sale_ok": False, "uom_id": kg.id}
kent = article("Mangue Kent calibrée", "MAT-KEN", 0, 260, **matiere)
tout_venant = article("Mangue tout-venant", "MAT-TVE", 0, 212, **matiere)
fruits = {
    "ANANAS": (article("Ananas frais", "MAT-ANA", 0, 195, **matiere), 2),
    "BISSAP": (article("Fleurs de bissap séchées", "MAT-BIS", 0, 2300, **matiere), 0.1),
    "COCKTAIL": (article("Purée de fruits mélangés", "MAT-PUR", 0, 800, **matiere), 0.2),
}
sucre = article("Sucre et arômes", "MAT-SUC", 0, 600, **matiere)
bouteille = article("Bouteille, bouchon et étiquette", "EMB-BOU", 0, 140, sale_ok=False)
for matiere_premiere in [kent, tout_venant, sucre, bouteille, *(f for f, _ in fruits.values())]:
    env["stock.quant"]._update_available_quantity(matiere_premiere, stock, 400000)  # noqa: F821

env["mrp.bom"].create(  # noqa: F821
    {
        "product_tmpl_id": JUS["MANGUE"].product_tmpl_id.id,
        "product_qty": 1,
        "bom_line_ids": [
            (0, 0, {"product_id": kent.id, "product_qty": 1.5}),
            (0, 0, {"product_id": bouteille.id, "product_qty": 1}),
            (0, 0, {"product_id": sucre.id, "product_qty": 0.05}),
        ],
    }
)

# --- Coûts : la bouteille augmente de 5 FCFA en avril ; le mélange des mangues fait passer le jus de 560 à 670. ---
COUTS = {
    "MANGUE": (560, 670),
    "ANANAS": (560, 565),
    "BISSAP": (400, 405),
    "COCKTAIL": (330, 335),
}

# --- Achats -----------------------------------------------------------------------------------------------------
verger = Partner.create({"name": "Vergers de la Savane", "is_company": True, "supplier_rank": 1})
negoce = Partner.create({"name": "Négoce Fruitier du Nord", "is_company": True, "supplier_rank": 1})
emballeur = Partner.create({"name": "Embouteillage Services", "is_company": True, "supplier_rank": 1})


def achat(fournisseur, produit, quantite, prix, jour):
    order = Purchase.create(
        {
            "partner_id": fournisseur.id,
            "date_order": jour,
            "order_line": [(0, 0, {"product_id": produit.id, "product_qty": quantite, "price_unit": prix})],
        }
    )
    order.write({"state": "purchase", "date_approve": jour})


for mois in range(1, 7):
    if mois <= 3:
        achat(verger, kent, 30000, 260, datetime(2026, mois, 3, 9))
        achat(emballeur, bouteille, 53000, 140, datetime(2026, mois, 4, 9))
    else:
        achat(verger, kent, 7500, 260, datetime(2026, mois, 3, 9))
        achat(negoce, tout_venant, 37500, 212, datetime(2026, mois, 3, 10))
        achat(emballeur, bouteille, 53000, 145, datetime(2026, mois, 4, 9))


# --- Fabrication : 20 000 bouteilles de mangue par mois, en quatre ordres --------------------------------------------
def fabriquer(jus, quantite, composants, jour):
    ordre = Production.create(
        {
            "product_id": jus.id,
            "product_qty": quantite,
            "bom_id": False,
            "date_start": jour,
            "move_raw_ids": [
                (0, 0, {"product_id": c.id, "product_uom": c.uom_id.id, "product_uom_qty": round(quantite * q, 2)})
                for c, q in composants
            ],
        }
    )
    ordre.action_confirm()
    ordre.qty_producing = quantite
    ordre._set_qty_producing()
    for move in ordre.move_raw_ids:
        move.quantity = move.product_uom_qty
        move.picked = True
    ordre.button_mark_done()
    ordre.with_context(force_date=True).write({"date_start": jour, "date_finished": jour})
    (ordre.move_raw_ids | ordre.move_finished_ids).write({"date": jour})
    (ordre.move_raw_ids | ordre.move_finished_ids).move_line_ids.write({"date": jour})


for mois in range(1, 7):
    if mois == 4:
        bouteille.standard_price = 145
    for semaine in range(4):
        # Un ordre sur quatre garde la mangue Kent à partir d'avril : c'est le groupe témoin.
        ancien = mois <= 3 or semaine == 1
        fruit = (kent, 1.5) if ancien else (tout_venant, 2.5)
        jour = datetime(2026, mois, 6 + 7 * semaine, 15)
        fabriquer(JUS["MANGUE"], 5000, [fruit, (bouteille, 1), (sucre, 0.05)], jour)
    for rang, (cle, quantite) in enumerate((("ANANAS", 13000), ("BISSAP", 10000), ("COCKTAIL", 10000))):
        jour = datetime(2026, mois, 8 + 5 * rang, 11)
        fabriquer(JUS[cle], quantite, [fruits[cle], (bouteille, 1), (sucre, 0.05)], jour)

# --- Ventes : 20 commandes par mois, quatre jus par commande ------------------------------------------------------
CLIENTS = [
    "Cash Central d'Adjouffou", "Superette La Corniche", "Hôtel des Trois Palmiers", "Dépôt Boissons Gesco",
    "Alimentation du Carrefour", "Cantines Réunies d'Abidjan", "Kiosques de la Baie", "Traiteur Saveurs d'Or",
    "Station Relais du Nord", "Marché Couvert d'Anono",
]  # fmt: skip
clients = [Partner.create({"name": nom, "is_company": True, "customer_rank": 1}) for nom in CLIENTS]
POIDS = [0.6, 0.8, 1, 1.2, 1.4]
BASE = {"MANGUE": 1000, "ANANAS": 650, "BISSAP": 500, "COCKTAIL": 500}


def commande(client, jour, lignes, etat="sale"):
    order = Sale.create(
        {
            "partner_id": client.id,
            "date_order": jour,
            "order_line": [
                (
                    0,
                    0,
                    {
                        "product_id": JUS[cle].id,
                        "product_uom_qty": quantite,
                        "price_unit": JUS[cle].list_price,
                        "purchase_price": cout,
                        "discount": remise,
                    },
                )
                for cle, quantite, cout, remise in lignes
            ],
        }
    )
    order.write({"state": etat, "date_order": jour})
    return order


for mois in range(1, 7):
    trimestre = 0 if mois <= 3 else 1
    for rang in range(20):
        client = clients[rang % 10]
        lignes = []
        for decalage, cle in enumerate(BASE):
            quantite = BASE[cle] * POIDS[(rang + decalage + mois) % 5]
            if trimestre and cle == "COCKTAIL":
                quantite *= 0.96  # léger recul du cocktail : fausse piste
            # Le commercial a relevé la remise de quatre clients au 2e trimestre, sur l'ananas : fausse piste.
            remise = (12 if trimestre else 5) if rang % 10 in (0, 3, 6, 9) and cle == "ANANAS" else 0
            lignes.append((cle, quantite, COUTS[cle][trimestre], remise))
        order = commande(client, datetime(2026, mois, 2 + rang, 10), lignes)
        # Données fausses : trois coûts oubliés en février gonflent la marge du 1er trimestre.
        if mois == 2 and rang in (7, 8, 9):
            order.order_line.filtered(lambda x: x.product_id == JUS["MANGUE"]).purchase_price = 0

# Devis jamais confirmés et commande annulée : à exclure de l'analyse.
commande(clients[2], datetime(2026, 5, 11, 9), [("MANGUE", 6000, 670, 0)], "draft")
commande(clients[5], datetime(2026, 3, 17, 9), [("ANANAS", 4000, 560, 0)], "sent")
commande(clients[8], datetime(2026, 6, 9, 9), [("MANGUE", 3000, 670, 0)], "cancel")
env.cr.commit()  # noqa: F821
