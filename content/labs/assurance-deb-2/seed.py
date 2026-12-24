"""Scénario assurance-deb-2 (injecté par l'API) : un produit habitation déjà en vente, deux produits à créer."""


def seed(odoo):
    annuel = odoo.search_read(
        "sale.subscription.plan", [("billing_period_unit", "=", "year"), ("billing_period_value", "=", 1)], ["id"]
    )[0]["id"]
    [modele] = odoo.call(
        "product.template",
        "create",
        vals_list=[
            {
                "name": "Prime Habitation Sérénité",
                "type": "service",
                "recurring_invoice": True,
                "list_price": 0,
                "taxes_id": [(6, 0, [])],
                "subscription_rule_ids": [
                    (0, 0, {"plan_id": annuel, "compute_price": "fixed", "fixed_price": 90000}),
                ],
            }
        ],
    )
    [article] = odoo.search_read("product.product", [("product_tmpl_id", "=", modele)], ["id"])
    odoo.call(
        "x_produit",
        "create",
        vals_list=[
            {
                "x_name": "Habitation Sérénité",
                "x_branche": "habitation",
                "x_article_id": article["id"],
                "x_conditions": "Plafonds par sinistre.",
                "x_garantie_ids": [
                    (0, 0, {"x_name": "Incendie", "x_taux": 100, "x_franchise": 50000, "x_plafond": 15000000}),
                    (0, 0, {"x_name": "Dégât des eaux", "x_taux": 90, "x_franchise": 25000, "x_plafond": 2000000}),
                ],
            }
        ],
    )
    odoo.call(
        "res.partner", "create", vals_list=[{"name": "Coursiers du Golfe", "is_company": True, "city": "Abidjan"}]
    )
