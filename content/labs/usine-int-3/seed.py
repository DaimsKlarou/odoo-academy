# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
# PM-0412 (rejeté) -> BN-31 (base) -> NM-201 et NM-202 (nectar, NM-202 mélangé) ; PM-0412 -> CM-077 (confiture).
# PM-0413 (sain) -> BN-32 -> NM-202 (en partie) et NM-203 ; PM-0413 -> CM-078.

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Nectars du Verger SARL", "city": "Songon", "country_id": ci.id})
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821
env["res.config.settings"].create(  # noqa: F821
    {"group_stock_production_lot": True, "group_stock_multi_locations": True}
).execute()

entrepot = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1)  # noqa: F821
stock = entrepot.lot_stock_id
clients = env.ref("stock.stock_location_customers")  # noqa: F821
fournisseurs = env.ref("stock.stock_location_suppliers")  # noqa: F821
kg = env.ref("uom.product_uom_kgm")  # noqa: F821
litre = env.ref("uom.product_uom_litre")  # noqa: F821
unite = env.ref("uom.product_uom_unit")  # noqa: F821
env["stock.location"].create({"name": "Quarantaine", "location_id": stock.id})  # noqa: F821


def article(nom, uom, cout, **valeurs):
    return env["product.product"].create(  # noqa: F821
        {
            "name": nom,
            "is_storable": True,
            "tracking": "lot",
            "uom_id": uom.id,
            "standard_price": cout,
            **valeurs,
        }
    )


def lot(produit, nom):
    return env["stock.lot"].create({"name": nom, "product_id": produit.id})  # noqa: F821


def partenaire(nom, adresse):
    return env["res.partner"].create(  # noqa: F821
        {"name": nom, "is_company": True, "city": "Abidjan", "country_id": ci.id, "email": f"{adresse}@example.com"}
    )


def remplir(mouvement, lots):
    """Remplace les lignes réservées du mouvement par les lots voulus : [(lot, quantité)]."""
    mouvement.move_line_ids.unlink()
    mouvement.move_line_ids = [
        (
            0,
            0,
            {
                "product_id": mouvement.product_id.id,
                "product_uom_id": mouvement.product_uom.id,
                "lot_id": un_lot.id,
                "quantity": quantite,
                "location_id": mouvement.location_id.id,
                "location_dest_id": mouvement.location_dest_id.id,
            },
        )
        for un_lot, quantite in lots
    ]
    mouvement.picked = True


def transfert(genre, partner, produit, origine, destination, quantite, lots=None):
    bon = env["stock.picking"].create(  # noqa: F821
        {
            "partner_id": partner.id,
            "picking_type_id": genre.id,
            "location_id": origine.id,
            "location_dest_id": destination.id,
            "move_ids": [
                (
                    0,
                    0,
                    {
                        "product_id": produit.id,
                        "product_uom_qty": quantite,
                        "location_id": origine.id,
                        "location_dest_id": destination.id,
                    },
                )
            ],
        }
    )
    bon.action_confirm()
    if lots:
        remplir(bon.move_ids, lots)
        bon.with_context(skip_backorder=True).button_validate()
    else:
        bon.action_assign()
    return bon


def nomenclature(produit, quantite, lignes):
    return env["mrp.bom"].create(  # noqa: F821
        {
            "product_tmpl_id": produit.product_tmpl_id.id,
            "product_qty": quantite,
            "product_uom_id": produit.uom_id.id,
            "consumption": "flexible",
            "bom_line_ids": [(0, 0, {"product_id": p.id, "product_qty": q}) for p, q in lignes],
        }
    )


def fabrique(bom, quantite, lot_fini, consommes):
    """Fabrique `quantite` dans `lot_fini` ; `consommes` : composant suivi par lot -> [(lot, quantité)]."""
    mo = env["mrp.production"].create(  # noqa: F821
        {"product_id": lot_fini.product_id.id, "bom_id": bom.id, "product_qty": quantite}
    )
    mo.action_confirm()
    mo.action_assign()
    mo.lot_producing_ids = lot_fini
    mo.qty_producing = quantite
    mo._set_qty_producing()
    for mouvement in mo.move_raw_ids:
        if mouvement.product_id in consommes:
            remplir(mouvement, consommes[mouvement.product_id])
        else:
            mouvement.picked = True
    mo.with_context(skip_consumption=True, skip_backorder=True).button_mark_done()
    assert mo.state == "done"  # noqa: S101


pulpe = article("Pulpe de mangue", kg, 900, sale_ok=False)
base = article("Base de nectar", litre, 600, sale_ok=False)
nectar = article("Nectar de mangue 1 L", unite, 550, list_price=1200)
confiture = article("Confiture de mangue 250 g", unite, 480, list_price=1100)
bouteille = article("Bouteille vide 1 L", unite, 120, tracking="none", sale_ok=False)
pot = article("Pot en verre 250 g", unite, 150, tracking="none", sale_ok=False)
for emballage in (bouteille, pot):
    env["stock.quant"].with_context(inventory_mode=True).create(  # noqa: F821
        {"product_id": emballage.id, "location_id": stock.id, "inventory_quantity": 1000}
    ).action_apply_inventory()

planteurs = partenaire("Coopérative Fruitière du Nord", "cooperative")
pm412, pm413 = lot(pulpe, "PM-0412"), lot(pulpe, "PM-0413")
transfert(entrepot.in_type_id, planteurs, pulpe, fournisseurs, stock, 200, [(pm412, 200)])
transfert(entrepot.in_type_id, planteurs, pulpe, fournisseurs, stock, 200, [(pm413, 200)])

bom_base = nomenclature(base, 100, [(pulpe, 50)])
bom_nectar = nomenclature(nectar, 10, [(base, 5), (bouteille, 10)])
bom_confiture = nomenclature(confiture, 4, [(pulpe, 1), (pot, 4)])
bn31, bn32 = lot(base, "BN-31"), lot(base, "BN-32")
fabrique(bom_base, 100, bn31, {pulpe: [(pm412, 50)]})
fabrique(bom_base, 100, bn32, {pulpe: [(pm413, 50)]})
nm201, nm202, nm203 = lot(nectar, "NM-201"), lot(nectar, "NM-202"), lot(nectar, "NM-203")
fabrique(bom_nectar, 120, nm201, {base: [(bn31, 60)]})
fabrique(bom_nectar, 60, nm202, {base: [(bn31, 20), (bn32, 10)]})
fabrique(bom_nectar, 100, nm203, {base: [(bn32, 50)]})
cm077, cm078 = lot(confiture, "CM-077"), lot(confiture, "CM-078")
fabrique(bom_confiture, 80, cm077, {pulpe: [(pm412, 20)]})
fabrique(bom_confiture, 40, cm078, {pulpe: [(pm413, 10)]})

for nom, adresse, produit, un_lot, quantite in (
    ("Supermarché Les Rôniers", "roniers", nectar, nm201, 70),
    ("Hôtel Baie Claire", "baieclaire", nectar, nm202, 40),
    ("Cantine Les Petits Baobabs", "cantine", confiture, cm077, 30),
    ("Épicerie du Débarcadère", "epicerie", nectar, nm203, 50),
    ("Boulangerie Fleur de Blé", "boulangerie", confiture, cm078, 10),
):
    transfert(entrepot.out_type_id, partenaire(nom, adresse), produit, stock, clients, quantite, [(un_lot, quantite)])
pirogue = transfert(entrepot.out_type_id, partenaire("Restaurant La Pirogue", "pirogue"), nectar, stock, clients, 30)
assert pirogue.move_ids.move_line_ids.lot_id == nm201, pirogue.move_ids.move_line_ids.lot_id.mapped("name")  # noqa: S101
quants = env["stock.quant"].search([("location_id", "=", stock.id), ("lot_id", "!=", False)])  # noqa: F821
restes = {quant.lot_id.name: quant.quantity for quant in quants}
attendus = {"PM-0412": 130, "BN-31": 20, "NM-201": 50, "NM-202": 20, "CM-077": 50}
attendus |= {"PM-0413": 140, "BN-32": 40, "NM-203": 50, "CM-078": 30}
assert restes == attendus, restes  # noqa: S101
env.cr.commit()  # noqa: F821
