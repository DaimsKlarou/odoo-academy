# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Ébénisterie de Songon", "city": "Songon", "country_id": ci.id})
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

# Seul le suivi par lots est déjà en service (les panneaux arrivent avec un numéro de lot).
env["res.config.settings"].create({"group_stock_production_lot": True}).execute()  # noqa: F821

stock = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1).lot_stock_id  # noqa: F821
m2 = env.ref("uom.product_uom_square_meter")  # noqa: F821


def article(code, nom, cout, quantite=0, **valeurs):
    produit = env["product.product"].create(  # noqa: F821
        {"name": nom, "default_code": code, "is_storable": True, "standard_price": cout, **valeurs}
    )
    if quantite:
        entree(produit, quantite)
    return produit


def entree(produit, quantite, lot=None):
    valeurs = {"product_id": produit.id, "location_id": stock.id, "inventory_quantity": quantite}
    if lot:
        valeurs["lot_id"] = env["stock.lot"].create({"name": lot, "product_id": produit.id}).id  # noqa: F821
    env["stock.quant"].with_context(inventory_mode=True).create(valeurs).action_apply_inventory()  # noqa: F821


panneau = article("PAN-18", "Panneau mélaminé 18 mm", 9500, uom_id=m2.id, tracking="lot")
entree(panneau, 12, "PAN-A")
entree(panneau, 30, "PAN-B")
article("COU-45", "Coulisse de tiroir 45 cm", 1800, 200)
article("VIS-40", "Vis 4 x 40", 25, 2000)
article("PLA-IRO", "Plateau iroko 160 x 80", 55000, 15)
article("PLA-TEC", "Plateau teck 160 x 80", 92000, 15)
article("PIE-ACI", "Pied acier 72 cm", 6500, 120)
article("HUI-TEC", "Huile pour teck, flacon", 4000, 30)
article("CAI-3T", "Caisson trois tiroirs", 0, sale_ok=False)
article("BUR-DIR", "Bureau « Directeur »", 0, list_price=285000)
env["res.partner"].create(  # noqa: F821
    {"name": "Résidence Les Rôniers", "is_company": True, "city": "Abidjan", "country_id": ci.id}
)
env.cr.commit()  # noqa: F821
