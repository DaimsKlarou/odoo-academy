# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
from datetime import date, datetime

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Maison Électro Angré", "street": "Boulevard Latrille", "city": "Abidjan", "country_id": ci.id})
# Plan comptable ivoirien SYSCOHADA (XOF, TVA 18 %), avant toute écriture.
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Partner = env["res.partner"]  # noqa: F821
Order = env["sale.order"]  # noqa: F821

env["res.users"].with_context(no_reset_password=True).create(  # noqa: F821
    {
        "name": "Nadège Kipré",
        "login": "nadege.kipre",
        "email": "nadege.kipre@example.com",
        "group_ids": [
            (4, env.ref("base.group_user").id),  # noqa: F821
            (4, env.ref("purchase.group_purchase_manager").id),  # noqa: F821
        ],
    }
)

# Article : référence, prix de vente, coût réel (facture fournisseur), quantité vendue en novembre, fournisseur.
# Ventes : 54 000 000 FCFA HT. Marge réelle : 4 860 000 (9 %). Le coût du ventilateur est saisi à 1 800 au lieu de
# 18 000 : Odoo affiche 1 620 000 FCFA de marge en trop, soit 6 480 000 (12 %).
ARTICLES = [
    ("Réfrigérateur 200 L", "FRO-200", 165000, 150000, 60, 0),
    ("Climatiseur split 1 CV", "CLI-010", 210000, 195000, 50, 0),
    ("Téléviseur 43 pouces", "TEL-043", 160000, 146000, 48, 1),
    ("Congélateur 300 L", "FRO-300", 260000, 240000, 30, 0),
    ("Cuisinière 4 feux", "CUI-004", 135000, 123000, 40, 2),
    ("Machine à laver 7 kg", "LAV-007", 195000, 180000, 25, 0),
    ("Support mural pour téléviseur", "TEL-901", 12000, 6000, 60, 1),
    ("Mixeur 1,5 L", "CUI-015", 18000, 15500, 75, 2),
    ("Fer à repasser", "LAV-101", 11500, 12500, 50, 2),
    ("Four à micro-ondes 20 L", "CUI-020", 45000, 41000, 50, 2),
    ("Bouilloire 1,7 L", "CUI-017", 8500, 7645, 100, 2),
    ("Ventilateur sur pied", "CLI-045", 21000, 18000, 100, 1),
]
COUT_FAUX = {"CLI-045": 1800}

articles = {}
for nom, ref, prix, cout, _quantite, _fournisseur in ARTICLES:
    articles[ref] = env["product.product"].create(  # noqa: F821
        {
            "name": nom,
            "default_code": ref,
            "type": "consu",
            "list_price": prix,
            "standard_price": COUT_FAUX.get(ref, cout),
            "invoice_policy": "order",
            "purchase_method": "purchase",
        }
    )

# Achats d'octobre : une commande et une facture par fournisseur.
fournisseurs = [
    ("Froid Import Vridi", "FIV-2610-118"),
    ("Image et Son Distribution", "ISD-7743"),
    ("Petit Ménager Grossiste", "PMG-10-0562"),
]
for rang, (nom, reference) in enumerate(fournisseurs):
    fournisseur = Partner.create({"name": nom, "is_company": True, "city": "Abidjan", "country_id": ci.id})
    achat = env["purchase.order"].create(  # noqa: F821
        {
            "partner_id": fournisseur.id,
            "partner_ref": f"DEV-{reference}",
            "date_order": datetime(2026, 10, 12 + rang, 9, 0),
            "order_line": [
                (0, 0, {"product_id": articles[ref].id, "product_qty": round(quantite * 1.2), "price_unit": cout})
                for _nom, ref, _prix, cout, quantite, source in ARTICLES
                if source == rang
            ],
        }
    )
    achat.button_confirm()
    achat.date_approve = datetime(2026, 10, 12 + rang, 10, 0)
    achat.action_create_invoice()
    achat.invoice_ids.write({"invoice_date": date(2026, 10, 20 + rang), "ref": reference})
    achat.invoice_ids.action_post()

clients = Partner.create(
    [
        {"name": nom, "is_company": True, "city": ville, "country_id": ci.id}
        for nom, ville in (
            ("Résidence Palm Club", "Abidjan"),
            ("Hôtel Le Baobab", "Yamoussoukro"),
            ("Boutique Confort Plus", "Abidjan"),
            ("Ménage Service Abobo", "Abidjan"),
            ("Établissements Zadi", "Daloa"),
            ("Résidence Étudiante du Campus", "Abidjan"),
            ("Électro Bassam", "Grand-Bassam"),
            ("Clinique Les Cocotiers", "Abidjan"),
        )
    ]
)


def commande(client, jour, lignes, etat="sale"):
    order = Order.create(
        {
            "partner_id": client.id,
            "order_line": [(0, 0, {"product_id": articles[r].id, "product_uom_qty": q}) for r, q in lignes],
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


# Novembre : chaque quantité vendue est répartie sur cinq des vingt commandes confirmées.
paniers = [[] for _ in range(20)]
for rang, (_nom, ref, _prix, _cout, quantite, _fournisseur) in enumerate(ARTICLES):
    part = quantite // 5
    for k in range(5):
        paniers[(rang + 4 * k) % 20].append((ref, part if k else quantite - 4 * part))
for rang, lignes in enumerate(paniers):
    commande(clients[rang % 8], datetime(2026, 11, 2 + rang, 10, 0), lignes)

# Bruit : octobre, décembre, un devis et une annulation en novembre (à écarter du calcul).
commande(clients[1], datetime(2026, 10, 27, 10, 0), [("CLI-010", 6), ("CLI-045", 10)])
commande(clients[2], datetime(2026, 12, 3, 10, 0), [("FRO-200", 4), ("TEL-901", 10)])
commande(clients[3], datetime(2026, 11, 18, 10, 0), [("FRO-300", 5)], "sent")
commande(clients[4], datetime(2026, 11, 20, 10, 0), [("LAV-007", 8)], "cancel")
env.cr.commit()  # noqa: F821
