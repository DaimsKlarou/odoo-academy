# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Noms, numéros et défauts sont calculés, donc toujours identiques.
from datetime import date, timedelta

ci = env.ref("base.ci")  # noqa: F821
bf = env.ref("base.bf")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Comptoirs Solaires Zéphyr", "street": "Avenue 16", "city": "Abidjan", "country_id": ci.id})

# --- Trois champs du réseau sur la fiche contact, comme un administrateur les crée dans Paramètres › Technique.
modele = env.ref("base.model_res_partner")  # noqa: F821
env["ir.model.fields"].create(  # noqa: F821
    [
        {
            "name": "x_nature",
            "field_description": "Nature",
            "model_id": modele.id,
            "ttype": "selection",
            "selection_ids": [
                (0, 0, {"value": valeur, "name": nom, "sequence": rang})
                for rang, (valeur, nom) in enumerate(
                    (("client", "Client"), ("boutique", "Boutique"), ("fournisseur", "Fournisseur"))
                )
            ],
        },
        {
            "name": "x_boutique_id",
            "field_description": "Boutique",
            "model_id": modele.id,
            "ttype": "many2one",
            "relation": "res.partner",
            "domain": "[('x_nature', '=', 'boutique')]",
        },
        {
            "name": "x_date_verification",
            "field_description": "Vérifiée le",
            "model_id": modele.id,
            "ttype": "date",
        },
    ]
)
env["ir.ui.view"].create(  # noqa: F821
    [
        {
            "name": "zephyr.contact.liste",
            "model": "res.partner",
            "inherit_id": env.ref("base.view_partner_tree").id,  # noqa: F821
            "arch": """<field name="email" position="before">
                <field name="ref" string="Référence" optional="show"/>
                <field name="x_nature" optional="show"/>
                <field name="x_boutique_id" optional="show"/>
                <field name="x_date_verification" optional="hide"/>
            </field>""",
        },
        {
            "name": "zephyr.contact.formulaire",
            "model": "res.partner",
            "inherit_id": env.ref("base.view_partner_form").id,  # noqa: F821
            "arch": """<field name="category_id" position="after">
                <field name="x_nature"/>
                <field name="x_boutique_id"/>
                <field name="x_date_verification"/>
            </field>""",
        },
        {
            "name": "zephyr.contact.recherche",
            "model": "res.partner",
            "inherit_id": env.ref("base.view_res_partner_filter").id,  # noqa: F821
            "arch": """<filter name="type_person" position="before">
                <filter string="Clients" name="zephyr_clients" domain="[('x_nature', '=', 'client')]"/>
                <separator/>
            </filter>""",
        },
    ]
)

Partner = env["res.partner"].with_context(tracking_disable=True)  # noqa: F821

VILLES = [
    "Abidjan", "Bouaké", "Daloa", "Korhogo", "Man", "San-Pédro", "Yamoussoukro", "Gagnoa", "Divo", "Soubré",
    "Abengourou", "Bondoukou", "Odienné", "Séguéla", "Dimbokro", "Agboville", "Dabou", "Bingerville", "Anyama",
    "Grand-Bassam", "Aboisso", "Adzopé", "Issia", "Sinfra", "Toumodi", "Tiassalé", "Katiola", "Ferkessédougou",
    "Boundiali", "Tengréla", "Duékoué", "Ouangolodougou", "Guiglo", "Bouna", "Sassandra", "Tabou", "Lakota",
    "Oumé", "Bongouanou", "Daoukro",
]  # fmt: skip
PRENOMS = [
    "Adjoua", "Aya", "Bintou", "Clément", "Désiré", "Edwige", "Fanta", "Gervais", "Hortense", "Ibrahim", "Josiane",
    "Kader", "Lucien", "Mariam", "Noël", "Odette", "Patrice", "Rokia", "Salif", "Thérèse",
]  # fmt: skip
NOMS = [
    "Adou", "Bédi", "Coulibaly", "Djédjé", "Ehouman", "Fofana", "Gnagne", "Hié", "Irié", "Kobénan", "Koné", "Lago",
    "Méité", "N'Dri", "Ouattara", "Pokou", "Sangaré", "Séka", "Tanoh", "Touré", "Vangah", "Wognin", "Yéo", "Zahui",
    "Zokou", "Bakayoko", "Diomandé", "Ettien", "Gbané", "Kacou", "Loba", "Niamké", "Soro", "Tiémélé", "Yapi", "Brou",
    "Assalé", "Dosso", "Goré", "Kipré",
]  # fmt: skip

boutiques = Partner.create(
    [
        {
            "name": f"B{s:02d} {ville}",
            "ref": f"B{s:02d}",
            "is_company": True,
            "x_nature": "boutique",
            "city": ville,
            "country_id": ci.id,
        }
        for s, ville in enumerate(VILLES, start=1)
    ]
)
Partner.create(
    [
        {"name": nom, "is_company": True, "x_nature": "fournisseur", "city": "Abidjan", "country_id": ci.id}
        for nom in ("Panneaux du Golfe", "Batteries Horizon", "Lampes et Câbles Réunis")
    ]
)
Partner.create({"name": "Rachelle Aké", "function": "Directrice du réseau", "city": "Abidjan", "country_id": ci.id})
echantillon, ecart, _rappeler = env["res.partner.category"].create(  # noqa: F821
    [{"name": "Échantillon octobre 2026"}, {"name": "Écart constaté"}, {"name": "À rappeler"}]
)

# --- Défauts, repérés par (boutique, rang du client dans la boutique).
SANS_BOUTIQUE = {(s, n) for s in (12, 17, 28) for n in range(1, 11)}
SANS_VILLE = {
    (s, n) for s, dernier in ((12, 10), (5, 6), (23, 8), (31, 4)) for n in range(1, dernier + 1)
}
SANS_TELEPHONE = {(23, n) for n in range(13, 19)} | {(s, 15) for s in range(1, 28) if s not in (12, 17, 23)}
INDICATIF_226 = {(s, 12) for s in (30, 32, 34, 36, 38, 40)}  # numéro burkinabè, pays resté Côte d'Ivoire
PAYS_FAUX = {(35, 12), (37, 12)}  # numéro ivoirien, pays Burkina Faso
BURKINA_SAINS = {(30, 14), (32, 14), (34, 14)}
EN_DOUBLE = [(s, 15) for s in (3, 8, 14, 20, 26)] + [
    (s, 17) for s in (1, 2, 4, 6, 7, 9, 10, 13, 15, 18, 19, 22, 25, 29, 33)
]
HOMONYMES = {(11, 16): "Awa Traoré", (27, 16): "Awa Traoré", (21, 16): "Yao Kouadio", (34, 16): "Yao Kouadio"}
ECARTS = {(s, 3) for s in (2, 9, 16, 24, 31, 39)}


def telephone(s, n):
    rang = (s - 1) * 19 + n - 1
    fin = f"{(rang * 79_193 + 123_457) % 10**6:06d}"
    if (s, n) in INDICATIF_226 | BURKINA_SAINS:
        return f"+226 70 {fin[:2]} {fin[2:4]} {fin[4:]}"
    return f"+225 {('07 07', '05 05', '01 01')[rang % 3]} {fin[:2]} {fin[2:]}"


def verification(j):
    """Un quart des fiches n'est pas fraîche : date vide ou de 2024 et 2025."""
    if j % 4 == 3:
        return False if j % 8 == 3 else date(2024, 3, 1) + timedelta(days=j % 600)
    return date(2026, 1, 1) + timedelta(days=j * 7 % 330)


def etiquettes(cle):
    s, n = cle
    ids = [echantillon.id] if n == 3 or (n == 4 and s <= 10) else []
    return [(6, 0, ids + ([ecart.id] if cle in ECARTS else []))]


CLES = [(s, n) for s in range(1, 41) for n in range(1, 20)]
clients = Partner.create(
    [
        {
            "name": HOMONYMES.get((s, n)) or f"{PRENOMS[j % 20]} {NOMS[(j // 20 + j) % 40]}",
            "ref": f"B{s:02d}-{n:04d}",
            "email": f"client.b{s:02d}.{n:02d}@example.com",
            "phone": False if (s, n) in SANS_TELEPHONE else telephone(s, n),
            "city": False
            if (s, n) in SANS_VILLE
            else ("Bobo-Dioulasso" if (s, n) in INDICATIF_226 | BURKINA_SAINS else VILLES[s - 1]),
            "country_id": bf.id if (s, n) in PAYS_FAUX | BURKINA_SAINS else ci.id,
            "x_nature": "client",
            "x_boutique_id": False if (s, n) in SANS_BOUTIQUE else boutiques[s - 1].id,
            "x_date_verification": verification(j),
            "category_id": etiquettes((s, n)),
        }
        for j, (s, n) in enumerate(CLES)
    ]
)
par_cle = dict(zip(CLES, clients, strict=True))
# Fiches en trop : même e-mail, pas de code client. Cinq d'entre elles sont seules à porter le téléphone.
for k, (s, n) in enumerate(EN_DOUBLE):
    nom = par_cle[(s, n)].name
    Partner.create(
        {
            "name": nom.upper() if k % 2 else nom.replace("é", "e").replace("è", "e").replace(" ", "  "),
            "email": f"client.b{s:02d}.{n:02d}@example.com",
            "phone": telephone(s, n),
            "city": VILLES[s - 1],
            "country_id": ci.id,
            "x_nature": "client",
            "x_boutique_id": boutiques[s - 1].id,
            "x_date_verification": verification(760 + k),
        }
    )

contacts = env.ref("base.group_partner_manager")  # noqa: F821
env["res.users"].with_context(no_reset_password=True).create(  # noqa: F821
    [
        {
            "name": nom,
            "login": login,
            "email": f"{login}@example.com",
            "group_ids": [(6, 0, [env.ref("base.group_user").id, contacts.id])],  # noqa: F821
        }
        for nom, login in (("Caissière B07", "caisse.b07"), ("Équipe logistique", "logistique"))
    ]
)
env.cr.commit()  # noqa: F821
