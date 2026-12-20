# Base saine du profil « grossiste » (Dépôt Forum, Adjamé), exécutée une fois dans `odoo shell` (Odoo 19).
# Toutes les données sont fictives. Les anomalies de l'étude de cas sont injectées ensuite par l'API (seed.py du défi).
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Dépôt Forum SARL",
        "street": "Boulevard Nangui Abrogoua",
        "street2": "Adjamé Forum",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 20 00 00 00",
    }
)
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

# Équipe commerciale : deux commerciaux (leur portefeuille seulement) et un responsable (tout voir, tout approuver).
Users = env["res.users"].with_context(no_reset_password=True)  # noqa: F821
salesman = env.ref("sales_team.group_sale_salesman")  # noqa: F821
manager = env.ref("sales_team.group_sale_manager")  # noqa: F821
koffi, aya, moussa = Users.create(
    [
        {"name": "Koffi Traoré", "login": "k.traore", "group_ids": [(6, 0, [salesman.id])]},
        {"name": "Aya Yao", "login": "a.yao", "group_ids": [(6, 0, [salesman.id])]},
        {"name": "Moussa Koné", "login": "m.kone", "group_ids": [(6, 0, [manager.id])]},
    ]
)

Partner = env["res.partner"]  # noqa: F821
city = {"city": "Abidjan", "country_id": ci.id, "is_company": True}
customers = Partner.create(
    [
        {**city, "name": "Demi-Gros Abobo", "user_id": koffi.id},
        {**city, "name": "Boutique Mandjou", "user_id": koffi.id},
        {**city, "name": "Cash & Carry Yopougon", "user_id": aya.id},
        {**city, "name": "Supérette Williamsville", "user_id": aya.id},
        {**city, "name": "Rizerie du Sud", "city": "San-Pédro"},
    ]
)
customers[0].credit_limit = 3_000_000  # plafond d'encours accordé par la direction financière

dry = env["product.category"].create({"name": "Alimentaire sec"})  # noqa: F821
Product = env["product.product"]  # noqa: F821
huile, sucre, riz = Product.create(
    [
        {
            "name": "Huile végétale (carton 4 × 5 L)", "default_code": "HUI-5", "type": "consu", "categ_id": dry.id,
            "is_storable": True, "list_price": 18000, "standard_price": 14000, "invoice_policy": "order",
        },
        {
            "name": "Sucre en morceaux (carton 24 × 1 kg)", "default_code": "SUC-1", "type": "consu",
            "categ_id": dry.id, "is_storable": True, "list_price": 15000, "standard_price": 11500,
            "invoice_policy": "order",
        },
        {
            "name": "Riz parfumé (sac de 25 kg)", "default_code": "RIZ-25", "type": "consu", "categ_id": dry.id,
            "is_storable": True, "list_price": 17500, "standard_price": 12000, "invoice_policy": "order",
        },
    ]
)  # fmt: skip
stock = env["stock.warehouse"].search([], limit=1).lot_stock_id  # noqa: F821
for product, qty in ((huile, 600), (sucre, 400)):
    env["stock.quant"]._update_available_quantity(product, stock, qty)  # noqa: F821
env.cr.commit()  # noqa: F821
