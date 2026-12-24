# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
from datetime import datetime

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Comptoir Ménager de Williamsville",
        "street": "Rue des Grossistes",
        "city": "Abidjan",
        "country_id": ci.id,
    }
)
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Partner = env["res.partner"]  # noqa: F821
entrepot = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1)  # noqa: F821
stock = entrepot.lot_stock_id


def societe(name, city="Abidjan"):
    return Partner.create({"name": name, "is_company": True, "city": city, "country_id": ci.id})


def article(name, price, weight, quantity):
    product = env["product.product"].create(  # noqa: F821
        {"name": name, "type": "consu", "is_storable": True, "list_price": price, "weight": weight}
    )
    if quantity:
        env["stock.quant"]._update_available_quantity(product, stock, quantity)  # noqa: F821
    return product


savon = article("Savon de ménage (carton)", 9000, 10, 80)
javel = article("Eau de javel 5 L (bidon)", 2500, 5, 40)
lessive = article("Lessive en poudre (carton)", 12000, 12, 15)
balai = article("Balai coco", 1500, 0.6, 25)


def commande(client, product, quantity, prevu):
    order = env["sale.order"].create(  # noqa: F821
        {"partner_id": client.id, "order_line": [(0, 0, {"product_id": product.id, "product_uom_qty": quantity})]}
    )
    order.action_confirm()
    order.picking_ids.scheduled_date = prevu
    return order


# La Cantine a commandé la première : elle a réservé 30 bidons sur 40, la Clinique n'en a plus que 10.
commande(societe("Cantine du Banco"), javel, 30, datetime(2026, 12, 14, 8, 0))
commande(societe("Lycée Les Palmiers"), balai, 25, datetime(2026, 12, 8, 11, 0))
commande(societe("Clinique des Cocotiers"), javel, 35, datetime(2026, 12, 8, 10, 0))
commande(societe("Grossiste du Poro", "Korhogo"), savon, 30, datetime(2026, 12, 8, 8, 30))

fournisseurs = env.ref("stock.stock_location_suppliers")  # noqa: F821
reception = env["stock.picking"].create(  # noqa: F821
    {
        "picking_type_id": entrepot.in_type_id.id,
        "partner_id": societe("Savonnerie du Sud").id,
        "origin": "Bon fournisseur SDS-2291",
        "scheduled_date": datetime(2026, 12, 8, 9, 0),
        "location_id": fournisseurs.id,
        "location_dest_id": stock.id,
        "move_ids": [
            (
                0,
                0,
                {
                    "product_id": lessive.id,
                    "product_uom_qty": 120,
                    "location_id": fournisseurs.id,
                    "location_dest_id": stock.id,
                },
            )
        ],
    }
)
reception.action_confirm()
env.cr.commit()  # noqa: F821
