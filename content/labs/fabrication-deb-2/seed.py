# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Pavés et Briques d'Anyama", "city": "Anyama", "country_id": ci.id})
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

# Les postes de travail sont déjà en service : le stagiaire ne règle rien.
env["res.config.settings"].create({"group_mrp_routings": True}).execute()  # noqa: F821

Product = env["product.product"]  # noqa: F821
Bom = env["mrp.bom"]  # noqa: F821
stock = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1).lot_stock_id  # noqa: F821
m3 = env.ref("uom.product_uom_cubic_meter")  # noqa: F821


def article(code, nom, cout, quantite=0, **valeurs):
    produit = Product.create(
        {"name": nom, "default_code": code, "is_storable": True, "standard_price": cout, **valeurs}
    )
    if quantite:
        env["stock.quant"].with_context(inventory_mode=True).create(  # noqa: F821
            {"product_id": produit.id, "location_id": stock.id, "inventory_quantity": quantite}
        ).action_apply_inventory()
    return produit


ciment = article("CIM-50", "Ciment, sac de 50 kg", 4800, 300)
sable = article("SAB-LAG", "Sable lagunaire", 9000, 60, uom_id=m3.id)
parpaing = article("PAR-15", "Parpaing creux de 15", 0, list_price=350)
bordure = article("BOR-T2", "Bordure de trottoir T2", 0, list_price=2500)
pave = article("PAV-AUT", "Pavé autobloquant", 0, list_price=300)

presse1 = env["mrp.workcenter"].create({"name": "Presse n° 1", "code": "PR1", "costs_hour": 9000})  # noqa: F821
presse2 = env["mrp.workcenter"].create({"name": "Presse n° 2", "code": "PR2", "costs_hour": 9000})  # noqa: F821
for numero, poste in ((1, presse1), (2, presse2)):
    env["maintenance.equipment"].create(  # noqa: F821
        {"name": f"Presse vibrante n° {numero}", "serial_no": f"PV-0{numero}", "workcenter_id": poste.id}
    )

# Nomenclatures écrites pour 100 pièces : un cycle de presse vaut 100 pièces.
for produit, poste, sacs, sable_m3, minutes in (
    (parpaing, presse1, 4, 1, 24),
    (bordure, presse1, 12, 2, 40),
    (pave, presse2, 3, 0.5, 20),
):
    Bom.create(
        {
            "product_tmpl_id": produit.product_tmpl_id.id,
            "product_qty": 100,
            "bom_line_ids": [
                (0, 0, {"product_id": ciment.id, "product_qty": sacs}),
                (0, 0, {"product_id": sable.id, "product_qty": sable_m3, "product_uom_id": m3.id}),
            ],
            "operation_ids": [(0, 0, {"name": "Moulage", "workcenter_id": poste.id, "time_cycle_manual": minutes})],
        }
    )

for produit, quantite, source in (
    (parpaing, 500, "Équipe du matin"),
    (bordure, 400, "Chantier de l'école"),
    (pave, 300, "Équipe de l'après-midi"),
):
    ordre = env["mrp.production"].create(  # noqa: F821
        {
            "product_id": produit.id,
            "product_qty": quantite,
            "origin": source,
            "date_start": "2026-12-09 07:00:00",
        }
    )
    ordre.action_confirm()
    ordre.action_assign()
env.cr.commit()  # noqa: F821
