# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Les comptes n'ont pas de mot de passe.
from datetime import datetime, timedelta

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Lagune Frais Distribution SARL",
        "street": "Zone portuaire de Vridi",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 21 00 00 10",
    }
)
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Users = env["res.users"].with_context(no_reset_password=True)  # noqa: F821
user = env.ref("base.group_user")  # noqa: F821
manager = env.ref("sales_team.group_sale_manager")  # noqa: F821
awa = Users.create(  # trop de droits : responsable des ventes au lieu de commerciale
    {"name": "Awa Touré", "login": "a.toure", "email": "a.toure@lagune-frais.example",
     "group_ids": [(6, 0, [user.id, manager.id])]}
)
Users.create(  # responsable de l'administration des ventes
    {"name": "Ibrahim Sangaré", "login": "i.sangare", "email": "i.sangare@lagune-frais.example",
     "group_ids": [(6, 0, [user.id, manager.id])]}
)

frais = env["product.category"].create({"name": "Produits frais"})  # noqa: F821
Product = env["product.product"]  # noqa: F821
yaourt = Product.create({"name": "Yaourt nature 1 L", "default_code": "YAO-1", "categ_id": frais.id,
                         "type": "consu", "list_price": 1200, "standard_price": 800})
lait = Product.create({"name": "Lait caillé sucré 500 ml", "default_code": "LCS-05", "categ_id": frais.id,
                       "type": "consu", "list_price": 700, "standard_price": 450})
bissap = Product.create({"name": "Jus de bissap 1 L", "default_code": "BIS-1", "categ_id": frais.id,
                         "type": "consu", "list_price": 1000, "standard_price": 600})

Partner = env["res.partner"]  # noqa: F821


def client(name, phone, street):
    return Partner.create({"name": name, "is_company": True, "phone": phone, "street": street,
                           "city": "Abidjan", "country_id": ci.id})


riviera = client("Supermarché Riviera Plus", "+225 07 01 02 03 04", "Riviera 3")
roxy = client("Grossiste Adjamé Roxy", "+225 07 05 06 07 08", "Adjamé Roxy")
siporex = client("Grossiste Yopougon Siporex", "+225 07 09 10 11 12", "Yopougon Siporex")
treich_a = client("Boutique Treichville Express", "+225 07 07 11 22 33", "Avenue 16, Treichville")
treich_b = client("Boutique Treichville Express SARL", "+225 07 07 11 22 33", "Avenue 16 Rue 12, Treichville")
angre = client("Épicerie Cocody Angré", "+225 07 13 14 15 16", "Angré 8e tranche")
zone4 = client("Kiosque Marcory Zone 4", "+225 07 17 18 19 20", "Zone 4")
port_bouet = client("Superette Port-Bouët", "+225 07 21 22 23 24", "Port-Bouët Gonzagueville")


def order(partner, days_ago, lines):
    so = env["sale.order"].create(  # noqa: F821
        {"partner_id": partner.id, "user_id": awa.id,
         "order_line": [(0, 0, {"product_id": p.id, "product_uom_qty": q}) for p, q in lines]}
    )
    so.action_confirm()
    so.date_order = datetime.now() - timedelta(days=days_ago)  # la confirmation remet la date à aujourd'hui


# Clients actifs : au moins une commande récente.
order(riviera, 6, [(yaourt, 300), (lait, 200)])
order(riviera, 32, [(bissap, 400)])
order(roxy, 10, [(yaourt, 500)])
order(siporex, 18, [(lait, 600)])
order(treich_a, 12, [(yaourt, 40)])
order(treich_a, 45, [(bissap, 30)])
order(treich_b, 20, [(lait, 50)])
order(treich_b, 60, [(yaourt, 25)])
# Clients dormants : dernière commande il y a plus de 90 jours.
order(angre, 120, [(yaourt, 20)])
order(zone4, 150, [(lait, 30)])
order(port_bouet, 200, [(bissap, 15)])

env.cr.commit()  # noqa: F821
