# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Noms et numéros sont calculés, donc toujours identiques.
from datetime import date, timedelta

ci = env.ref("base.ci")  # noqa: F821
bf = env.ref("base.bf")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Quincaillerie du Rail", "street": "Avenue 8", "city": "Abidjan", "country_id": ci.id})
# Plan comptable ivoirien SYSCOHADA (XOF, TVA 18 %), avant toute écriture.
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Partner = env["res.partner"].with_context(tracking_disable=True)  # noqa: F821

GENRES = ["Menuiserie", "Ferronnerie", "Bâtiment", "Plomberie", "Électricité", "Entreprise"]
NOMS = [
    "Adou", "Bédi", "Coulibaly", "Djédjé", "Ehouman", "Fofana", "Gnagne", "Hié", "Irié", "Kobénan", "Koné", "Lago",
    "Méité", "N'Dri", "Ouattara", "Pokou", "Sangaré", "Séka", "Tanoh", "Touré", "Vangah", "Wognin", "Yéo", "Zahui",
    "Zokou", "Bakayoko", "Diomandé", "Ettien", "Gbané", "Kacou", "Loba", "Niamké", "Soro", "Tiémélé", "Yapi", "Brou",
    "Assalé", "Dosso", "Goré", "Kipré",
]  # fmt: skip
VILLES = ["Abidjan", "Bouaké", "Daloa", "Yamoussoukro", "San-Pédro", "Korhogo"]
INCOMPLETS = {33: "07 58 21", 101: "0545 12 3", 187: "27 21 30"}
# Rang du client -> autres écritures de son nom (une fiche en trop par écriture).
DOUBLONS = {
    12: ["MENUISERIE COULIBALY"],
    21: ["Plomberie  Djedje"],
    45: ["PLOMBERIE HIE"],
    58: ["electricite kobenan"],
    74: ["Bâtiment  Méité", "BATIMENT MEITE"],
    92: ["BATIMENT POKOU"],
    110: ["BATIMENT TANOH"],
    128: ["batiment wognin"],
    146: ["BATIMENT ZOKOU"],
    163: ["Ferronnerie  Ettien"],
    199: ["Ferronnerie Tiemele"],
    220: ["ELECTRICITE ASSALE"],
}


def numero(rang):
    """Dix chiffres, sans indicatif."""
    return ("0707", "0505", "0101")[rang % 3] + f"{(rang * 79_193 + 123_457) % 10**6:06d}"


def brut(rang):
    """Les écritures rencontrées dans les anciens fichiers."""
    n = numero(rang)
    paires = [n[i : i + 2] for i in range(0, 10, 2)]
    return [n, " ".join(paires), "-".join(paires), ".".join(paires), "00225" + n, "+225" + n][rang // 2 % 6]


def propre(rang):
    return Partner._phone_format(number=numero(rang), country=ci, force_format="INTERNATIONAL")


clients = Partner.create(
    [
        {
            "name": f"{GENRES[rang % 6]} {NOMS[rang // 6]}",
            "ref": f"C{rang:03d}",
            "is_company": True,
            "email": f"client{rang:03d}@example.com",
            "phone": INCOMPLETS.get(rang) or (brut(rang) if rang % 2 == 0 else propre(rang)),
            "city": VILLES[rang % 6],
            "country_id": ci.id,
            "customer_rank": 1,
        }
        for rang in range(240)
    ]
)
copies = {
    rang: Partner.create(
        [
            {
                "name": nom,
                "is_company": True,
                "email": f"client{rang:03d}@example.com",
                "phone": brut(rang),
                "country_id": ci.id,
                "customer_rank": 1,
            }
            for nom in noms
        ]
    )
    for rang, noms in DOUBLONS.items()
}
# Dates de création : la fiche en trop est parfois la plus ancienne, donc proposée comme principale par Odoo.
PLUS_ANCIENNES = (12, 74, 92, 146)
env.flush_all()  # noqa: F821
for rang, fiches in copies.items():
    for fiche, annee in ((clients[rang], 2024), *((f, 2023 if rang in PLUS_ANCIENNES else 2025) for f in fiches)):
        env.cr.execute(  # noqa: F821
            "UPDATE res_partner SET create_date = %s WHERE id = %s", [date(annee, 3, 1 + fiche.id % 28), fiche.id]
        )
env.invalidate_all()  # noqa: F821
# Homonymes : même nom, entreprises différentes. À ne pas fusionner.
Partner.create(
    [
        {
            "name": nom,
            "ref": ref,
            "is_company": True,
            "email": email,
            "phone": propre(500 + rang),
            "city": ville,
            "country_id": ci.id,
            "customer_rank": 1,
        }
        for rang, (nom, ref, email, ville) in enumerate(
            (
                ("Comptoir de l'Espérance", "H01", "esperance.abidjan@example.com", "Abidjan"),
                ("Comptoir de l'Espérance", "H02", "esperance.bouake@example.com", "Bouaké"),
                ("Chantiers Modernes", "H03", "modernes.daloa@example.com", "Daloa"),
                ("Chantiers Modernes", "H04", "modernes.korhogo@example.com", "Korhogo"),
            )
        )
    ]
)
# Clients du Burkina Faso : numéros justes, avec leur propre indicatif.
Partner.create(
    [
        {
            "name": nom,
            "ref": f"B{rang:02d}",
            "is_company": True,
            "email": f"burkina{rang:02d}@example.com",
            "phone": f"+226 70 {rang}1 {rang}2 {rang}3",
            "city": "Bobo-Dioulasso",
            "country_id": bf.id,
            "customer_rank": 1,
        }
        for rang, nom in enumerate(("Matériaux Kénédougou", "Quincaillerie du Houet", "Bâtir Faso Négoce"), start=1)
    ]
)

FAMILLES = {
    "PLO": ("Plomberie", ["Coude PVC", "Tube PVC", "Robinet", "Raccord laiton", "Siphon", "Flexible"]),
    "ELE": ("Électricité", ["Câble souple", "Interrupteur", "Prise", "Disjoncteur", "Gaine", "Douille"]),
    "PEI": ("Peinture", ["Peinture à l'eau", "Peinture à huile", "Enduit", "Rouleau", "Pinceau", "Diluant"]),
    "OUT": ("Outillage", ["Marteau", "Pince", "Tournevis", "Scie", "Truelle", "Niveau"]),
    "VIS": ("Visserie", ["Vis à bois", "Vis à métaux", "Boulon", "Écrou", "Cheville", "Rondelle"]),
}
articles = env["product.product"]  # noqa: F821
for code, (famille, bases) in FAMILLES.items():
    categorie = env["product.category"].create({"name": famille})  # noqa: F821
    articles |= articles.create(
        [
            {
                "name": f"{bases[rang % 6]}, modèle {rang // 6 + 1}",
                "default_code": f"{code}-{rang + 1:03d}",
                "type": "consu",
                "categ_id": False if rang % 3 == 0 else categorie.id,
                "list_price": 500 + 250 * rang,
            }
            for rang in range(36)
        ]
    )

# Factures : deux par client en double, une par fiche en trop, une pour trente autres clients.
a_facturer = []
for rang, fiches in copies.items():
    a_facturer += [(clients[rang], rang), (clients[rang], rang + 1)]
    a_facturer += [(fiche, rang + 2 + k) for k, fiche in enumerate(fiches)]
a_facturer += [(clients[rang], rang) for rang in range(1, 240, 8)]
factures = env["account.move"].create(  # noqa: F821
    [
        {
            "move_type": "out_invoice",
            "partner_id": fiche.id,
            "invoice_date": date(2026, 9, 1) + timedelta(days=graine % 75),
            "invoice_line_ids": [
                (0, 0, {"product_id": articles[graine % 180].id, "quantity": 10 + graine % 20, "price_unit": 2500})
            ],
        }
        for fiche, graine in a_facturer
    ]
)
factures.action_post()
env.cr.commit()  # noqa: F821
