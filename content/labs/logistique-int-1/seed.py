# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Distribution Les Cauris SARL", "city": "Yopougon", "country_id": ci.id})
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821
env["res.config.settings"].create({"group_stock_multi_locations": True}).execute()  # noqa: F821

entrepot = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1)  # noqa: F821
stock = entrepot.lot_stock_id
Emplacement = env["stock.location"]  # noqa: F821
allee_a = Emplacement.create({"name": "Allée A", "location_id": stock.id})
allee_b = Emplacement.create({"name": "Allée B", "location_id": stock.id})

magasinier = env.ref("stock.group_stock_user")  # noqa: F821
interne = env.ref("base.group_user")  # noqa: F821
for nom, login in (("Awa Sangaré", "awa"), ("Koffi Brou", "koffi")):
    env["res.users"].create(  # noqa: F821
        {"name": nom, "login": login, "group_ids": [(6, 0, [interne.id, magasinier.id])]}
    )


def partenaire(nom, **valeurs):
    return env["res.partner"].create(  # noqa: F821
        {"name": nom, "is_company": True, "city": "Abidjan", "country_id": ci.id, **valeurs}
    )


def article(nom, prix, allee=None, **valeurs):
    produit = env["product.product"].create(  # noqa: F821
        {"name": nom, "is_storable": True, "list_price": prix, "standard_price": prix * 0.7, **valeurs}
    )
    if allee:
        env["stock.quant"].with_context(inventory_mode=True).create(  # noqa: F821
            {"product_id": produit.id, "location_id": allee.id, "inventory_quantity": 400}
        ).action_apply_inventory()
    return produit


def commande(client, *lignes, confirmer=True):
    vente = env["sale.order"].create(  # noqa: F821
        {
            "partner_id": partenaire(client).id,
            "order_line": [(0, 0, {"product_id": p.id, "product_uom_qty": q}) for p, q in lignes],
        }
    )
    if confirmer:
        vente.action_confirm()
        vente.picking_ids.action_assign()
        assert vente.picking_ids.state == "assigned"  # noqa: S101
    return vente


huile = article("Huile végétale 5 L", 7500, allee_a)
riz = article("Riz parfumé 5 kg", 4200, allee_a)
savon = article("Savon de ménage, carton", 6000, allee_b)
javel = article("Eau de Javel, carton", 5400, allee_b)
grand_large = partenaire("Papeterie Grand Large")
coffret = article("Coffret de rentrée", 9500, seller_ids=[(0, 0, {"partner_id": grand_large.id, "price": 6500})])

commande("Supérette Le Raphia", (huile, 10), (savon, 6))
commande("Alimentation Bel Horizon", (riz, 24), (javel, 8))
commande("Maquis du Rond-Point", (huile, 12))
commande("Clinique Sainte-Aurore", (savon, 5), (javel, 5))
commande("Pressing des Deux Ponts", (savon, 15), (javel, 10))
commande("Épicerie La Gerbe", (riz, 30), (huile, 6), (savon, 4))

for magasin, quantite in (("Magasin Port-Bouët", 40), ("Magasin Abobo", 35), ("Magasin Bingerville", 25)):
    commande(magasin, (coffret, quantite), confirmer=False)
env.cr.commit()  # noqa: F821
