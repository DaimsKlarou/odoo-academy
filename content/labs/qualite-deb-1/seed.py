# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Les Eaux d'Akandjé SARL", "city": "Bingerville", "country_id": ci.id})
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821
env.ref("base.user_admin").tz = "Africa/Abidjan"  # noqa: F821

env["res.users"].create(  # noqa: F821
    {
        "name": "Yao Brindou",
        "login": "yao.brindou",
        "email": "yao.brindou@akandje.example",
        "tz": "Africa/Abidjan",
        "group_ids": [
            (6, 0, [env.ref("quality.group_quality_user").id, env.ref("stock.group_stock_user").id])  # noqa: F821
        ],
    }
)
env.ref("base.group_user").implied_ids += env.ref("stock.group_stock_multi_locations")  # noqa: F821

entrepot = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1)  # noqa: F821
stock = entrepot.lot_stock_id
quarantaine = env["stock.location"].create(  # noqa: F821
    {"name": "Quarantaine", "location_id": entrepot.view_location_id.id, "usage": "internal"}
)
emballages = env["product.category"].create({"name": "Emballages"})  # noqa: F821


def article(nom, code, cout, prix=0, **valeurs):
    return env["product.product"].create(  # noqa: F821
        {
            "name": nom,
            "default_code": code,
            "type": "consu",
            "is_storable": True,
            "standard_price": cout,
            "list_price": prix,
            **valeurs,
        }
    )


preforme = article("Préforme PET 28 g", "PREF-28", 35, categ_id=emballages.id)
bouchon = article("Bouchon bleu 28 mm", "BOU-28", 8, categ_id=emballages.id)
etiquette = article("Étiquette Akandjé 1,5 L", "ETI-15", 6, categ_id=emballages.id)
bouteille = article("Bouteille d'eau Akandjé 1,5 L", "EAU-15", 90, 200)

env["mrp.bom"].create(  # noqa: F821
    {
        "product_tmpl_id": bouteille.product_tmpl_id.id,
        "product_qty": 1,
        "bom_line_ids": [
            (0, 0, {"product_id": preforme.id, "product_qty": 1}),
            (0, 0, {"product_id": bouchon.id, "product_qty": 1}),
            (0, 0, {"product_id": etiquette.id, "product_qty": 1}),
        ],
    }
)
for produit, quantite in ((preforme, 12000), (bouchon, 15000), (etiquette, 2500)):
    env["stock.quant"]._update_available_quantity(produit, stock, quantite)  # noqa: F821

# Le seul contrôle existant : l'étiquette, à la réception.
env["quality.point"].create(  # noqa: F821
    {
        "title": "Étiquette : couleurs et numéro de lot",
        "picking_type_ids": [(6, 0, entrepot.in_type_id.ids)],
        "product_ids": [(6, 0, etiquette.ids)],
        "measure_on": "product",
        "test_type_id": env.ref("quality_control.test_type_passfail").id,  # noqa: F821
        "failure_location_ids": [(6, 0, quarantaine.ids)],
        "note": "<p>Comparer 10 étiquettes avec le modèle signé. Le numéro de lot doit être lisible.</p>",
    }
)

fournisseur = env["res.partner"].create(  # noqa: F821
    {"name": "Imprimerie des Deux Plateaux", "is_company": True, "city": "Abidjan", "country_id": ci.id}
)
quai = env.ref("stock.stock_location_suppliers")  # noqa: F821
arrivage = env["stock.picking"].create(  # noqa: F821
    {
        "partner_id": fournisseur.id,
        "picking_type_id": entrepot.in_type_id.id,
        "location_id": quai.id,
        "location_dest_id": stock.id,
        "origin": "AR-0412",
        "move_ids": [
            (
                0,
                0,
                {
                    "product_id": etiquette.id,
                    "product_uom_qty": 8000,
                    "location_id": quai.id,
                    "location_dest_id": stock.id,
                },
            )
        ],
    }
)
arrivage.action_confirm()
env.cr.commit()  # noqa: F821
