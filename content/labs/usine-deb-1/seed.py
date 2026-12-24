# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
from datetime import datetime

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {"name": "Broyage Cacao d'Anyama", "street": "Zone industrielle", "city": "Abidjan", "country_id": ci.id}
)
# Plan comptable ivoirien SYSCOHADA (XOF, TVA 18 %), avant toute écriture.
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

bureaux = company.resource_calendar_id
bureaux.name = "Horaires des bureaux (40 h)"

# Les ordres de travail sont activés ; l'option Sous-produits ne l'est pas : c'est à l'apprenant de la trouver.
env["res.config.settings"].create({"group_mrp_routings": True, "group_uom": True}).execute()  # noqa: F821

kg = env.ref("uom.product_uom_kgm")  # noqa: F821
unite = env.ref("uom.product_uom_unit")  # noqa: F821
categorie = env["product.category"].create({"name": "Cacao", "property_cost_method": "average"})  # noqa: F821


def article(name, code, uom, **values):
    return env["product.product"].create(  # noqa: F821
        {
            "name": name,
            "default_code": code,
            "is_storable": True,
            "categ_id": categorie.id,
            "uom_id": uom.id,
            **values,
        }
    )


feves = article("Fèves de cacao", "FEVE", kg, standard_price=1800, sale_ok=False)
vides = article("Carton vide 25 kg", "CART-VIDE", unite, standard_price=600, sale_ok=False)
beurre = article("Beurre de cacao en vrac", "BEURRE", kg)
article("Tourteau de cacao", "TOURTEAU", kg)
article("Coques de cacao", "COQUE", kg)
article("Beurre de cacao, carton de 25 kg", "BEURRE-25", unite)

stock = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1).lot_stock_id  # noqa: F821
for produit, quantite in ((feves, 10000), (vides, 200)):
    env["stock.quant"].with_context(inventory_mode=True).create(  # noqa: F821
        {"product_id": produit.id, "location_id": stock.id, "inventory_quantity": quantite}
    ).action_apply_inventory()

env["res.partner"].create(  # noqa: F821
    {"name": "Conditionnement du Banco", "is_company": True, "city": "Abidjan", "country_id": ci.id}
)

presse = env["mrp.workcenter"].create(  # noqa: F821
    {"name": "Presse", "code": "PRESSE", "costs_hour": 40000, "time_start": 30, "resource_calendar_id": bureaux.id}
)
nomenclature = env["mrp.bom"].create(  # noqa: F821
    {
        "product_tmpl_id": beurre.product_tmpl_id.id,
        "product_qty": 370,
        "product_uom_id": kg.id,
        "bom_line_ids": [(0, 0, {"product_id": feves.id, "product_qty": 1000, "product_uom_id": kg.id})],
        "operation_ids": [(0, 0, {"name": "Pressage", "workcenter_id": presse.id, "time_cycle_manual": 240})],
    }
)
ordre = env["mrp.production"].create(  # noqa: F821
    {
        "product_id": beurre.id,
        "bom_id": nomenclature.id,
        "product_qty": 740,
        "product_uom_id": kg.id,
        "origin": "Lot 1",
        "date_start": datetime(2026, 12, 14, 6, 0),
    }
)
ordre.action_confirm()
env.cr.commit()  # noqa: F821
