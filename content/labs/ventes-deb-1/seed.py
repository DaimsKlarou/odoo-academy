# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Matériaux Cocody SARL",
        "street": "Boulevard Latrille",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 22 00 00 00",
    }
)
# À l'installation, Odoo charge un plan comptable générique (USD, TVA 15 %) : on charge le plan ivoirien
# SYSCOHADA (XOF, TVA 18 %) avant toute écriture.
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Partner = env["res.partner"]  # noqa: F821
btp, quincaillerie = Partner.create(
    [
        {"name": "BTP Cocody SARL", "is_company": True, "city": "Abidjan", "country_id": ci.id},
        {"name": "Quincaillerie Adjamé", "is_company": True, "city": "Abidjan", "country_id": ci.id},
    ]
)

Product = env["product.product"]  # noqa: F821
ciment, fer = Product.create(
    [
        {"name": "Ciment CPJ 45 (sac de 50 kg)", "type": "consu", "list_price": 6500, "invoice_policy": "order"},
        {"name": "Fer à béton 10 mm (barre de 12 m)", "type": "consu", "list_price": 4200, "invoice_policy": "order"},
    ]
)

# Devis préparé pour la Quincaillerie Adjamé, que le client a refusé.
env["sale.order"].create(  # noqa: F821
    {
        "partner_id": quincaillerie.id,
        "note": "Devis préparé le 12 novembre",
        "order_line": [(0, 0, {"product_id": ciment.id, "product_uom_qty": 30})],
    }
)
env.cr.commit()  # noqa: F821
