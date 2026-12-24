# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Coût juste d'un carton après les hausses justifiées : 5 590 FCFA.
from datetime import datetime, timedelta

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Savonnerie Belle Mousse", "street": "Zone artisanale", "city": "Abidjan", "country_id": ci.id})
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821
env["res.config.settings"].create({"group_mrp_routings": True}).execute()  # noqa: F821

entrepot = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1)  # noqa: F821
stock = entrepot.lot_stock_id
clients = env.ref("stock.stock_location_customers")  # noqa: F821
kg = env.ref("uom.product_uom_kgm")  # noqa: F821
unite = env.ref("uom.product_uom_unit")  # noqa: F821
productif = env.ref("mrp.block_reason7")  # noqa: F821
vitesse = env.ref("mrp.block_reason4")  # noqa: F821
categorie = env["product.category"].create(  # noqa: F821
    {"name": "Atelier savon", "property_cost_method": "average"}
)


def article(nom, uom, cout=0, **valeurs):
    return env["product.product"].create(  # noqa: F821
        {
            "name": nom,
            "is_storable": True,
            "categ_id": categorie.id,
            "uom_id": uom.id,
            "standard_price": cout,
            "sale_ok": False,
            **valeurs,
        }
    )


def entree(produit, quantite):
    quant = env["stock.quant"].with_context(inventory_mode=True)  # noqa: F821
    quant.create(
        {"product_id": produit.id, "location_id": stock.id, "inventory_quantity": quantite}
    ).action_apply_inventory()


huile = article("Huile de palme raffinée", kg, 650)
soude = article("Soude caustique", kg, 500)
parfum = article("Parfum citronnelle", kg, 12000)
vide = article("Carton vide", unite, 250)
savon = article("Savon de ménage 24 x 400 g", unite, sale_ok=True, purchase_ok=False, list_price=7500)
liquide = article("Savon liquide 5 L", unite, 3100, sale_ok=True, purchase_ok=False, list_price=4800)
for produit, quantite in ((huile, 3000), (soude, 600), (parfum, 42), (vide, 900), (liquide, 60)):
    entree(produit, quantite)

poste = env["mrp.workcenter"]  # noqa: F821
cuisson = poste.create({"name": "Cuisson", "costs_hour": 15000})
decoupe = poste.create({"name": "Découpe", "costs_hour": 8000})
recette = env["mrp.bom"].create(  # noqa: F821
    {
        "product_tmpl_id": savon.product_tmpl_id.id,
        "product_qty": 100,
        "consumption": "flexible",
        "bom_line_ids": [
            (0, 0, {"product_id": huile.id, "product_qty": 600}),
            (0, 0, {"product_id": soude.id, "product_qty": 90}),
            (0, 0, {"product_id": parfum.id, "product_qty": 2}),
            (0, 0, {"product_id": vide.id, "product_qty": 100}),
        ],
        "operation_ids": [
            (0, 0, {"name": "Cuisson et coulage", "workcenter_id": cuisson.id, "time_cycle_manual": 120}),
            (0, 0, {"name": "Découpe et mise en carton", "workcenter_id": decoupe.id, "time_cycle_manual": 90}),
        ],
    }
)


def ordre(nom, debut, temps):
    """Fabrique 100 cartons ; `temps` : pour chaque opération, la liste (minutes, motif)."""
    mo = env["mrp.production"].create(  # noqa: F821
        {
            "name": nom,
            "product_id": savon.id,
            "bom_id": recette.id,
            "product_qty": 100,
            "date_start": debut,
        }
    )
    mo.action_confirm()
    mo.action_assign()
    for operation, lignes in zip(mo.workorder_ids, temps, strict=True):
        heure = debut
        for minutes, motif in lignes:
            fin = heure + timedelta(minutes=minutes)
            env["mrp.workcenter.productivity"].create(  # noqa: F821
                {
                    "workorder_id": operation.id,
                    "workcenter_id": operation.workcenter_id.id,
                    "date_start": heure,
                    "date_end": fin,
                    "loss_id": motif.id,
                }
            )
            heure = fin
        debut = debut + timedelta(minutes=120)
    mo.qty_producing = 100
    mo._set_qty_producing()
    mo.with_context(skip_consumption=True, skip_backorder=True).button_mark_done()
    return mo


octobre = ordre("OF-2026-097", datetime(2026, 10, 14, 14, 0), [[(120, productif)], [(90, productif)]])
client = env["res.partner"].create({"name": "Grossiste du Mail", "is_company": True})  # noqa: F821
livraison = env["stock.picking"].create(  # noqa: F821
    {
        "partner_id": client.id,
        "picking_type_id": entrepot.out_type_id.id,
        "location_id": stock.id,
        "location_dest_id": clients.id,
        "move_ids": [
            (
                0,
                0,
                {
                    "product_id": savon.id,
                    "product_uom_qty": 100,
                    "location_id": stock.id,
                    "location_dest_id": clients.id,
                },
            )
        ],
    }
)
livraison.action_confirm()
livraison.action_assign()
livraison.move_ids.picked = True
livraison.button_validate()

# Hausses justifiées.
huile.standard_price = 700
decoupe.costs_hour = 10000
# Première erreur : 20 kg de parfum au lieu de 2. Seconde : chronomètre de cuisson oublié jusqu'au lendemain 16 h.
recette.bom_line_ids.filtered(lambda ligne: ligne.product_id == parfum).product_qty = 20
novembre = ordre("OF-2026-118", datetime(2026, 11, 26, 14, 0), [[(120, productif), (1440, vitesse)], [(90, productif)]])
octobre.date_finished = datetime(2026, 10, 14, 17, 30)
novembre.date_finished = datetime(2026, 11, 27, 16, 0)
env.flush_all()  # noqa: F821
assert round(savon.standard_price) == 11350, savon.standard_price  # noqa: S101
env.cr.commit()  # noqa: F821
