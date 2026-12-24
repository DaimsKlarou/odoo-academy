# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Papeterie des Flamboyants",
        "street": "Boulevard du 7 Décembre",
        "city": "Abidjan",
        "country_id": ci.id,
    }
)
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

entrepot = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1)  # noqa: F821
stock = entrepot.lot_stock_id


def societe(name, city="Abidjan"):
    return env["res.partner"].create(  # noqa: F821
        {"name": name, "is_company": True, "city": city, "country_id": ci.id}
    )


def article(name, price, weight, quantity, **values):
    product = env["product.product"].create(  # noqa: F821
        {
            "name": name,
            "type": "consu",
            "is_storable": True,
            "list_price": price,
            "weight": weight,
            **values,
        }
    )
    if quantity:
        env["stock.quant"]._update_available_quantity(product, stock, quantity)  # noqa: F821
    return product


# L'ancien modèle n'est plus vendu, mais sa fiche porte encore le code imprimé sur le nouveau cahier.
article("Cahier grand format (ancien modèle)", 600, 0.4, 0, barcode="6180001000019")
cahier = article("Cahier 200 pages", 750, 0.4, 480)
ramette = article("Ramette A4", 3500, 2.5, 200)
stylo = article("Stylo bleu", 150, 0.01, 1000)


def devis(client, lignes):
    return env["sale.order"].create(  # noqa: F821
        {
            "partner_id": client.id,
            "order_line": [(0, 0, {"product_id": p.id, "product_uom_qty": q}) for p, q in lignes],
        }
    )


devis(societe("Lycée du Canal"), [(cahier, 48), (ramette, 10), (stylo, 100)]).action_confirm()
devis(societe("Collège Moderne de Daloa", "Daloa"), [(ramette, 24)])
env.cr.commit()  # noqa: F821
