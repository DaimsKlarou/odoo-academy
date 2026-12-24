# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
from datetime import datetime

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Matériaux Treichville SARL",
        "street": "Avenue 8",
        "city": "Abidjan",
        "country_id": ci.id,
    }
)
# Plan comptable ivoirien SYSCOHADA (XOF, TVA 18 %), avant toute écriture.
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

# Euro actif, parité fixe : 1 EUR = 655,957 FCFA.
euro = env.ref("base.EUR")  # noqa: F821
euro.active = True
euro.rate_ids.unlink()
env["res.currency.rate"].create(  # noqa: F821
    {"currency_id": euro.id, "company_id": company.id, "name": "2026-01-01", "inverse_company_rate": 655.957}
)

# Le plan ivoirien ne propose aucun journal pour les coûts logistiques : sans lui, la fiche ne s'enregistre pas.
company.lc_journal_id = env["account.journal"].search(  # noqa: F821
    [("type", "=", "general"), ("company_id", "=", company.id)], limit=1
)

# Par défaut, Odoo garde deux décimales pour le volume : 0,0125 m³ deviendrait 0,01.
env["decimal.precision"].search([("name", "=", "Volume")]).digits = 4  # noqa: F821

Partner = env["res.partner"]  # noqa: F821
Product = env["product.product"]  # noqa: F821
Partner.create(
    {
        "name": "Cerámica Sol y Barro",
        "is_company": True,
        "city": "Valence",
        "country_id": env.ref("base.es").id,  # noqa: F821
        "property_purchase_currency_id": euro.id,
    }
)
local = Partner.create(
    {"name": "Robinetterie du Canal", "is_company": True, "city": "Abidjan", "country_id": ci.id}
)
Partner.create(
    [
        {"name": nom, "is_company": True, "city": "Abidjan", "country_id": ci.id}
        for nom in ("Compagnie Maritime du Golfe", "Manutention du Quai Sud", "Lagune Transit SARL")
    ]
)

categorie = env["product.category"].create(  # noqa: F821
    {"name": "Produits importés", "property_cost_method": "average", "property_valuation": "periodic"}
)
m2 = env.ref("uom.product_uom_square_meter", raise_if_not_found=False)  # noqa: F821
Product.create(
    {
        "name": "Carrelage grès 60x60",
        "is_storable": True,
        "categ_id": categorie.id,
        "list_price": 12500,
        "weight": 20,
        "volume": 0.0125,
        **({"uom_id": m2.id} if m2 else {}),
    }
)
Product.create(
    {"name": "Lavabo céramique", "is_storable": True, "categ_id": categorie.id, "list_price": 39000}
)
robinet = Product.create(
    {
        "name": "Robinet mélangeur",
        "is_storable": True,
        "categ_id": categorie.id,
        "list_price": 16000,
        "weight": 1.2,
        "volume": 0.004,
    }
)
Product.create(
    [
        {"name": nom, "type": "service", "list_price": 0, "sale_ok": False}
        for nom in ("Fret maritime", "Droits et taxes de douane", "Manutention portuaire")
    ]
)

# Un achat local, reçu en novembre : aucun frais d'importation ne le concerne.
commande = env["purchase.order"].create(  # noqa: F821
    {
        "partner_id": local.id,
        "date_order": datetime(2026, 11, 9, 9),
        "order_line": [(0, 0, {"product_id": robinet.id, "product_qty": 200, "price_unit": 9000})],
    }
)
commande.button_confirm()
reception = commande.picking_ids
for mouvement in reception.move_ids:
    mouvement.quantity = mouvement.product_uom_qty
    mouvement.picked = True
reception.button_validate()
env.cr.commit()  # noqa: F821
