# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Le fichier d'export de la boutique (data.json, dossier du lab monté dans /lab) est joint à la fiche
# « Boutique en ligne (export) » ; les 8 premières commandes ont déjà été importées par un premier script.
import json

ci = env.ref("base.ci")  # noqa: F821
xof = env.ref("base.XOF")  # noqa: F821
xof.active = True

env.company.write(  # noqa: F821
    {
        "name": "Brico-Abidjan SARL",
        "street": "Boulevard du Gabon",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 21 11 11 11",
        "currency_id": xof.id,
    }
)

raw = open("/lab/data.json", "rb").read()  # noqa: SIM115
data = json.loads(raw.decode("utf-8"))

products = {}
for item in data["produits"]:
    product = env["product.product"].create(  # noqa: F821
        {
            "name": item["nom"],
            "default_code": item["sku"],
            "type": "consu",
            "list_price": item["prix"],
            "standard_price": round(item["prix"] * 0.75),
        }
    )
    products[item["sku"]] = product

boutique = env["res.partner"].create(  # noqa: F821
    {"name": "Boutique en ligne (export)", "is_company": True, "city": "Abidjan", "country_id": ci.id}
)
env["ir.attachment"].create(  # noqa: F821
    {
        "name": "commandes-boutique.json",
        "raw": raw,
        "mimetype": "application/json",
        "res_model": "res.partner",
        "res_id": boutique.id,
    }
)

partners = {}
for commande in data["commandes"][:8]:  # import fait maison interrompu après 8 commandes
    client = commande["client"]
    if client["email"] not in partners:
        partners[client["email"]] = env["res.partner"].create(  # noqa: F821
            {"name": client["nom"], "email": client["email"], "country_id": ci.id}
        )
    env["sale.order"].create(  # noqa: F821
        {
            "partner_id": partners[client["email"]].id,
            "client_order_ref": commande["ref"],
            "order_line": [
                (0, 0, {"product_id": products[ligne["sku"]].id, "product_uom_qty": ligne["qte"]})
                for ligne in commande["lignes"]
            ],
        }
    )
env.cr.commit()  # noqa: F821
