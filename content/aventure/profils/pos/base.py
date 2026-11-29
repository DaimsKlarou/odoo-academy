# Base saine du profil « pos », exécutée une fois dans `odoo shell` (Odoo 19). Toutes les données sont fictives.
# Les anomalies propres à chaque défi sont injectées ensuite par l'API (seed.py du défi).
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Boutique Marcory Distribution SARL",
        "street": "Zone 4, Rue du Canal",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 21 00 00 00",
    }
)
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

# Catalogue : un article simple et un article à variantes (couleur), tous deux vendables en caisse.
Attribute = env["product.attribute"]  # noqa: F821
couleur = Attribute.create(
    {
        "name": "Couleur",
        "create_variant": "always",
        "value_ids": [(0, 0, {"name": "Rouge"}), (0, 0, {"name": "Bleu"})],
    }
)
rouge, bleu = couleur.value_ids.sorted("id")
pagne = env["product.template"].create(  # noqa: F821
    {
        "name": "Pagne wax 6 yards",
        "type": "consu",
        "is_storable": True,
        "available_in_pos": True,
        "list_price": 15000,
        "standard_price": 9000,
        "attribute_line_ids": [(0, 0, {"attribute_id": couleur.id, "value_ids": [(6, 0, [rouge.id, bleu.id])]})],
    }
)
variants = {v.product_template_variant_value_ids.product_attribute_value_id.name: v for v in pagne.product_variant_ids}
variants["Rouge"].write({"default_code": "PAG-ROU", "barcode": "2250000100011"})
variants["Bleu"].write({"default_code": "PAG-BLE", "barcode": "2250000100028"})
sac = env["product.product"].create(  # noqa: F821
    {
        "name": "Sac de riz parfumé 5 kg",
        "default_code": "RIZ-5",
        "barcode": "2250000200010",
        "type": "consu",
        "is_storable": True,
        "available_in_pos": True,
        "list_price": 4500,
        "standard_price": 3600,
    }
)
stock = env["stock.warehouse"].search([], limit=1).lot_stock_id  # noqa: F821
for product in (*variants.values(), sac):
    env["stock.quant"]._update_available_quantity(product, stock, 80)  # noqa: F821

# Un point de vente configuré : crée les modes de paiement Espèces, Carte et Compte client.
config = env["pos.config"].create({"name": "Boutique Marcory"})  # noqa: F821
for method in config.payment_method_ids:
    if method.is_cash_count:
        method.name = "Espèces"
    elif method.journal_id:
        method.name = "Carte bancaire"

# Un caissier avec les droits « Point de vente : Utilisateur » uniquement.
caissier = env["res.users"].create(  # noqa: F821
    {
        "name": "Mariam Kouadio",
        "login": "caissiere.marcory",
        "email": "caissiere.marcory@example.test",
        "company_ids": [(6, 0, [company.id])],
        "company_id": company.id,
    }
)
env.ref("base.group_user").write({"user_ids": [(4, caissier.id)]})  # noqa: F821
env.ref("point_of_sale.group_pos_user").write({"user_ids": [(4, caissier.id)]})  # noqa: F821
env.cr.commit()  # noqa: F821
