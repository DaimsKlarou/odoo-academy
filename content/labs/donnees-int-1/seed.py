# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives et calculées, donc toujours identiques. Pièges voulus : voir check.py.
from datetime import date

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {"name": "Thés et Infusions du Vallon", "street": "Rue des Jardins", "city": "Abidjan", "country_id": ci.id}
)
# Plan comptable ivoirien SYSCOHADA (XOF, TVA 18 %), avant toute écriture.
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821
env["res.config.settings"].create({"group_uom": True}).execute()  # noqa: F821

euro = env.ref("base.EUR")  # noqa: F821
euro.active = True
euro.rate_ids.unlink()
env["res.currency.rate"].create({"currency_id": euro.id, "name": date(2023, 1, 1), "rate": 1 / 655.957})  # noqa: F821

unite = env.ref("uom.product_uom_unit")  # noqa: F821
carton = env["uom.uom"].create({"name": "Carton de 12", "relative_factor": 12, "relative_uom_id": unite.id})  # noqa: F821

FAMILLES = {
    "Thés verts": ["Thé vert à la menthe", "Thé vert nature", "Thé vert citron", "Thé vert gingembre"],
    "Thés noirs": ["Thé noir du matin", "Thé noir vanille", "Thé noir épicé"],
    "Infusions": ["Kinkéliba", "Bissap séché", "Citronnelle", "Moringa", "Verveine"],
    "Coffrets ; cadeaux": ["Coffret découverte", "Coffret fêtes"],
}
articles = env["product.product"]  # noqa: F821
for famille, noms in FAMILLES.items():
    categorie = env["product.category"].create({"name": famille})  # noqa: F821
    for nom in noms:
        rang = len(articles)
        articles |= articles.create(
            {
                "name": nom,
                "default_code": f"THE-{rang + 1:02d}",
                "type": "consu",
                "categ_id": categorie.id,
                "list_price": 1500 + 250 * rang + (9000 if famille.startswith("Coffrets") else 0),
                "taxes_id": [(5, 0, 0)],
            }
        )

ENSEIGNES = ["Épicerie", "Supérette", "Hôtel", "Salon de thé", "Boutique"]
LIEUX = ["des Lagunes", "du Banco", "de la Paix", "des Palmiers", "du Carrefour", "de l'Étoile"]
clients = env["res.partner"].create(  # noqa: F821
    [
        {"name": f"{e} {lieu}", "is_company": True, "city": "Abidjan", "country_id": ci.id, "customer_rank": 1}
        for e in ENSEIGNES
        for lieu in LIEUX
    ]
)
export = env["res.partner"].create(  # noqa: F821
    [
        {"name": n, "is_company": True, "city": v, "country_id": env.ref("base.fr").id, "customer_rank": 1}  # noqa: F821
        for n, v in (("Comptoir Tropical de Nantes", "Nantes"), ("Maison des Saveurs du Sud", "Marseille"))
    ]
)


def ligne(graine, en_euros):
    article = articles[graine % len(articles)]
    par_carton = graine % 5 == 0
    prix = article.list_price * (12 if par_carton else 1)
    return (
        0,
        0,
        {
            "product_id": article.id,
            "quantity": 1 + graine % 7 if par_carton else 6 + graine % 40,
            "product_uom_id": (carton if par_carton else unite).id,
            "price_unit": round(prix / 655.957, 2) if en_euros else prix,
            "discount": (0, 0, 5, 0, 10, 0, 15)[graine % 7],
            "tax_ids": [(5, 0, 0)],
        },
    )


def transport(montant):
    return (0, 0, {"name": "Transport", "quantity": 1, "price_unit": montant, "tax_ids": [(5, 0, 0)]})


def valeurs(rang, annee, mois):
    """La facture numéro `rang` : client, date, référence et lignes dépendent seulement de son rang."""
    en_euros = rang % 11 == 0
    partenaire = export[rang % 2] if en_euros else clients[rang * 7 % len(clients)]
    lignes = [ligne(rang * 13 + 5 * k, en_euros) for k in range(2 + rang % 2)]
    if rang % 6 == 0:
        lignes.append(transport(45 if en_euros else 15000))
    return {
        "move_type": "out_invoice",
        "partner_id": partenaire.id,
        "currency_id": euro.id if en_euros else company.currency_id.id,
        "invoice_date": date(annee, mois, 1 + rang * 5 % 28),
        "ref": f"BC-{rang:04d}" if rang % 4 else False,
        "invoice_line_ids": lignes,
    }


PAR_MOIS = 14
MOIS = [(2023, 12)] + [(a, m) for a in (2024, 2025) for m in range(1, 13)] + [(2026, 1)]
fiches = [valeurs(i * PAR_MOIS + k + 1, a, m) for i, (a, m) in enumerate(MOIS) for k in range(PAR_MOIS)]
Move = env["account.move"].with_context(tracking_disable=True)  # noqa: F821

# Piège : un brouillon abandonné, plus ancien que la vraie facture, avec la même référence et le même montant.
ANCIENS_BROUILLONS = (57, 205)
Move.create([fiches[rang - 1] for rang in ANCIENS_BROUILLONS])

factures = Move.create(fiches)
parti = {rang: factures[rang - 1] for rang in range(1, len(factures) + 1)}

# Piège : quinze factures reprises deux fois (même client, référence, date et montant).
DOUBLONS = [r for r in range(23, 345, 22) if r % 4][:15]
doubles = Move.create([fiches[rang - 1] for rang in DOUBLONS])
# Piège : une commande livrée en deux fois, donc deux vraies factures avec la même référence et la même date.
partielles = Move.create(
    [{**fiches[rang - 1], "invoice_line_ids": [ligne(rang + 3, rang % 11 == 0)]} for rang in (33, 90, 154, 211, 299)]
)
# Piège : deux ventes identiques le même jour, sans référence. Ce ne sont pas des doublons.
sans_reference = Move.create([fiches[rang - 1] for rang in (40, 128, 236, 312)])

BROUILLONS = {rang for rang in parti if rang % 37 == 5}
ANNULEES = {rang for rang in parti if rang % 29 == 9}
for rang, facture in parti.items():
    if rang not in BROUILLONS and rang not in ANNULEES:
        facture.action_post()
for rang in ANNULEES - BROUILLONS:
    parti[rang].button_cancel()
(doubles | partielles | sans_reference).action_post()

# Avoirs : un retour partiel de la première ligne, le mois suivant.
AVOIRS = [r for r in parti if r % 13 == 4 and r not in BROUILLONS | ANNULEES and r <= 25 * PAR_MOIS]
for numero, rang in enumerate(AVOIRS):
    facture = parti[rang]
    premiere = facture.invoice_line_ids[0]
    annee, mois = divmod(facture.invoice_date.year * 12 + facture.invoice_date.month, 12)
    avoir = Move.create(
        {
            "move_type": "out_refund",
            "partner_id": facture.partner_id.id,
            "currency_id": facture.currency_id.id,
            "invoice_date": date(annee, mois + 1, 10),
            "ref": f"Retour {facture.name}",
            "invoice_line_ids": [
                (
                    0,
                    0,
                    {
                        "product_id": premiere.product_id.id,
                        "quantity": max(1, premiere.quantity // 3),
                        "product_uom_id": premiere.product_uom_id.id,
                        "price_unit": premiere.price_unit,
                        "discount": premiere.discount,
                        "tax_ids": [(5, 0, 0)],
                    },
                )
            ],
        }
    )
    if numero % 9 != 8:  # quelques avoirs restent en brouillon : ils ne comptent pas
        avoir.action_post()
env.cr.commit()  # noqa: F821
