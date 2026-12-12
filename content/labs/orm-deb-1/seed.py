# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
ci = env.ref("base.ci")  # noqa: F821
xof = env.ref("base.XOF")  # noqa: F821
xof.active = True

env.company.write(  # noqa: F821
    {
        "name": "Pharmacie Riviera Palmeraie",
        "street": "Boulevard Latrille",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 22 00 00 00",
        "currency_id": xof.id,
    }
)

Product = env["product.product"]  # noqa: F821
Partner = env["res.partner"]  # noqa: F821

current = [
    ("Sirop contre la toux 100 ml", 2500),
    ("Compresses stériles (boîte de 20)", 1800),
    ("Thermomètre frontal", 9500),
    ("Gel hydroalcoolique 500 ml", 3200),
    ("Vitamine C 500 mg (tube de 20)", 2100),
    ("Pansements assortis (boîte de 40)", 1500),
    ("Sérum physiologique (boîte de 20 unidoses)", 1700),
]
old = [
    "[ANCIEN] Sirop pédiatrique format 60 ml",
    "[ANCIEN] Thermomètre à mercure",
    "[ANCIEN] Pastilles pour la gorge (boîte de 24)",
    "[ANCIEN] Pansements classiques",
    "[ANCIEN] Coton hydrophile 250 g",
]
products = Product.create(
    [{"name": name, "type": "consu", "list_price": price, "standard_price": round(price * 0.7)} for name, price in current]
    + [{"name": name, "type": "consu", "list_price": 1000, "standard_price": 700} for name in old]
)

# Nombre de commandes CONFIRMÉES par client, plus des devis non confirmés (qui ne comptent pas).
clients = {
    "Clinique Les Lauriers": (5, 0),
    "Centre de santé de Yopougon": (4, 1),
    "Mme Fatou Cissé": (3, 0),
    "Dispensaire d'Abobo": (2, 0),
    "M. Yves N'Guessan": (1, 2),
    "Pharmacie du Port": (1, 4),  # 4 devis seulement : ne doit PAS être fidèle
    "Mme Rose Aka": (0, 0),
}
Order = env["sale.order"]  # noqa: F821
for name, (confirmed, quotes) in clients.items():
    partner = Partner.create({"name": name, "city": "Abidjan", "country_id": ci.id})
    for index in range(confirmed + quotes):
        order = Order.create(
            {
                "partner_id": partner.id,
                "order_line": [(0, 0, {"product_id": products[index % 7].id, "product_uom_qty": 1 + index})],
            }
        )
        if index < confirmed:
            order.action_confirm()
env.cr.commit()  # noqa: F821
