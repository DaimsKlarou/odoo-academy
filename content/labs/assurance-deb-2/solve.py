"""Bonne correction de assurance-deb-2 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def plan(odoo, nom, mois):
    return odoo.call(
        "sale.subscription.plan",
        "create",
        vals_list=[{"name": nom, "billing_period_value": mois, "billing_period_unit": "month"}],
    )[0]


def article(odoo, nom, tarifs, **autres):
    [modele] = odoo.call(
        "product.template",
        "create",
        vals_list=[
            {
                "name": nom,
                "type": "service",
                "recurring_invoice": True,
                "list_price": 0,
                "taxes_id": [(6, 0, [])],
                "subscription_rule_ids": [
                    (0, 0, {"plan_id": p, "compute_price": "fixed", "fixed_price": prix}) for p, prix in tarifs.items()
                ],
                **autres,
            }
        ],
    )
    return odoo.search_read("product.product", [("product_tmpl_id", "=", modele)], ["id"])[0]["id"]


def produit(odoo, nom, branche, article_id, garanties, conditions=""):
    lignes = [
        (0, 0, {"x_name": g, "x_taux": t, "x_franchise": f, "x_plafond": p, "x_carence_jours": c})
        for g, t, f, p, c in garanties
    ]
    return odoo.call(
        "x_produit",
        "create",
        vals_list=[
            {"x_name": nom, "x_branche": branche, "x_article_id": article_id, "x_conditions": conditions,
             "x_garantie_ids": lignes}
        ],
    )[0]  # fmt: skip


def solve(odoo):
    unites = {
        p["billing_period_unit"]: p["id"]
        for p in odoo.search_read(
            "sale.subscription.plan", [("billing_period_value", "=", 1)], ["billing_period_unit"]
        )
    }
    semestre, trimestre = plan(odoo, "Semestriel", 6), plan(odoo, "Trimestriel", 3)
    auto = article(odoo, "Prime Auto Liberté", {unites["year"]: 240000, semestre: 126000})
    sante = article(odoo, "Prime Santé Famille", {unites["month"]: 45000, trimestre: 132000})
    produit_auto = produit(
        odoo, "Auto Liberté", "auto", auto,
        [("Responsabilité civile", 100, 0, 0, 0), ("Bris de glace", 100, 25000, 300000, 0),
         ("Vol", 80, 100000, 6000000, 0)],
    )  # fmt: skip
    produit(
        odoo, "Santé Famille", "sante", sante,
        [("Consultation", 80, 0, 500000, 30), ("Optique", 70, 0, 100000, 90),
         ("Hospitalisation", 90, 0, 3000000, 0)],
        "Plafonds par assuré et par année de contrat.",
    )  # fmt: skip
    client = odoo.search_read("res.partner", [("name", "=", "Coursiers du Golfe")], ["id"])[0]["id"]
    [devis] = odoo.call(
        "sale.order",
        "create",
        vals_list=[{"partner_id": client, "plan_id": semestre, "order_line": [(0, 0, {"product_id": auto})]}],
    )
    odoo.call(
        "x_police",
        "create",
        vals_list=[
            {
                "x_name": "POL-AUTO-2001",
                "x_produit_id": produit_auto,
                "x_souscripteur_id": client,
                "x_date_effet": "2027-01-01",
                "x_date_echeance": "2027-12-31",
                "x_etat": "projet",
                "x_capital": 8500000,
                "x_prime_annuelle": 252000,
                "x_abonnement_id": devis,
            }
        ],
    )
