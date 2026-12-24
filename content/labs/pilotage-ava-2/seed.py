# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives, et identiques à chaque fois (graine fixe). Les comptes n'ont pas de mot de passe.
import random
from datetime import datetime, timedelta

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Comptoir des Peintures de Biétry", "street": "Boulevard de Marseille", "city": "Abidjan",
               "country_id": ci.id})
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821
env["res.config.settings"].create({"group_discount_per_so_line": True}).execute()  # noqa: F821

interne = env.ref("base.group_user")  # noqa: F821
Users = env["res.users"].with_context(no_reset_password=True)  # noqa: F821
comptes = {}
for login, nom, fonction, groupe in (
    ("a.tanoh", "Armand Tanoh", "Directeur général", "project.group_project_manager"),
    ("s.adou", "Solange Adou", "Directrice commerciale", "sales_team.group_sale_manager"),
    ("i.fofana", "Ismaël Fofana", "Responsable logistique", "project.group_project_user"),
    ("n.kacou", "Nadia Kacou", "Directrice financière", "project.group_project_user"),
):
    droits = [interne.id, env.ref("project.group_project_user").id, env.ref(groupe).id]  # noqa: F821
    comptes[login] = Users.create({"name": nom, "login": login, "email": f"{login}@peintures-bietry.example",
                                   "group_ids": [(6, 0, droits)]})
    comptes[login].partner_id.function = fonction

tirage = random.Random(2026)
Equipe = env["crm.team"]  # noqa: F821
equipes = {zone: Equipe.create({"name": zone, "user_id": comptes["s.adou"].id}) for zone in ("Abidjan", "Intérieur")}
Tag = env["crm.tag"]  # noqa: F821
retard, essai = Tag.create([{"name": "Livrée en retard"}, {"name": "Test"}])
articles = env["product.product"].create([  # noqa: F821
    {"name": nom, "default_code": code, "type": "service", "list_price": prix}
    for nom, code, prix in (
        ("Peinture acrylique blanche 20 kg", "PEI-20", 32000),
        ("Peinture à huile grise 5 kg", "PEI-05", 14000),
        ("Enduit de rebouchage 25 kg", "END-25", 11000),
        ("Vernis bois 5 L", "VER-05", 21000),
        ("Antirouille 4 kg", "ANT-04", 17000),
    )
])
Partner = env["res.partner"]  # noqa: F821
noms = {
    "Abidjan": ["Bâti Services Cocody", "Décor Plus Angré", "Quincaillerie du Banco", "Rénov Habitat Marcory",
                "Peintres Réunis d'Abobo", "Résidence Les Alizés", "Garage Moderne Vridi", "Façades du Plateau"],
    "Intérieur": ["Chantier Hôtel du Centre", "Dépôt Peinture Yamoussoukro", "Bâtisseurs de Bouaké",
                  "Quincaillerie de Daloa", "Menuiserie du Sud-Comoé"],
}
clients = {
    zone: Partner.create([{"name": n, "is_company": True, "country_id": ci.id} for n in liste])
    for zone, liste in noms.items()
}
client_test = Partner.create({"name": "Client Test (formation)", "is_company": True, "country_id": ci.id})
AVANT = (datetime(2026, 4, 1, 9), 91)
APRES = (datetime(2026, 7, 1, 9), 92)
# (zone, période, devis confirmés, dont livrés en retard, devis annulés, remises possibles)
LOTS = (
    ("Abidjan", AVANT, 48, 6, 72, (5, 8, 10, 15, 20)),
    ("Intérieur", AVANT, 48, 24, 72, (5, 8, 10, 15, 20)),
    ("Abidjan", APRES, 80, 10, 120, (0, 0, 5, 5, 8, 10, 12)),
    ("Intérieur", APRES, 22, 11, 33, (0, 0, 5, 5, 8, 10, 12)),
)
valeurs, sorts, jours = [], [], []


def devis(zone, jour, remise, sort, tags=(), client=None):
    """Prépare un devis ; `sort` vaut « confirme », « annule » ou « ouvert ». Grosse commande, grosse remise."""
    client = client or tirage.choice(clients[zone])
    taille = 1 + remise // 5
    lignes = [
        (0, 0, {"product_id": p.id, "product_uom_qty": tirage.randint(4, 12) * taille, "discount": remise})
        for p in tirage.sample(list(articles), tirage.randint(1, 3))
    ]
    valeurs.append({"partner_id": client.id, "team_id": equipes[zone].id, "date_order": jour, "order_line": lignes,
                    "user_id": comptes["s.adou"].id, "tag_ids": [(6, 0, [t.id for t in tags])]})
    sorts.append(sort)
    jours.append(jour)


def jour_de(periode):
    debut, duree = periode
    return debut + timedelta(days=tirage.randrange(duree), hours=tirage.randrange(8))


chantier = clients["Intérieur"][0]
for zone, periode, confirmes, en_retard, annules, remises in LOTS:
    # Le grand chantier de l'intérieur se termine fin juin : plus aucune commande ensuite.
    possibles = [c for c in clients[zone] if c != chantier or periode is AVANT]
    for i in range(confirmes):
        client = chantier if zone == "Intérieur" and periode is AVANT and i % 2 else tirage.choice(possibles)
        devis(zone, jour_de(periode), tirage.choice(remises), "confirme", (retard,) if i < en_retard else (), client)
    for _ in range(annules):
        devis(zone, jour_de(periode), tirage.choice(remises), "annule", (), tirage.choice(possibles))
# Pièges : commandes de test, commandes hors période, devis encore ouverts.
for i in range(8):
    devis("Abidjan", datetime(2026, 8, 3 + i, 10), 40, "confirme", (essai, retard) if i < 4 else (essai,), client_test)
for jour in (datetime(2026, 3, 30, 10), datetime(2026, 3, 31, 16), datetime(2026, 10, 1, 9), datetime(2026, 10, 2, 11)):
    devis("Intérieur", jour, 20, "confirme", (retard,), clients["Intérieur"][2])
for i in range(6):
    devis("Abidjan", datetime(2026, 9, 24 + i, 15), 5, "ouvert")

commandes = env["sale.order"].create(valeurs)  # noqa: F821
for sort, methode in (("confirme", "action_confirm"), ("annule", "_action_cancel")):
    ids = [c.id for c, s in zip(commandes, sorts, strict=True) if s == sort]
    getattr(commandes.browse(ids), methode)()
for commande, jour in zip(commandes, jours, strict=True):
    commande.date_order = jour  # la confirmation remet la date à aujourd'hui

Tag = env["project.tags"]  # noqa: F821
Tag.create({"name": "Décision"})
projet = env["project.project"].create({  # noqa: F821
    "name": "Plan d'action - 3e trimestre 2026", "user_id": comptes["a.tanoh"].id,
    "type_ids": [(0, 0, {"name": nom, "sequence": i}) for i, nom in enumerate(("À faire", "En cours", "Terminé"), 1)],
})
env["project.task"].create([  # noqa: F821
    {"name": nom, "project_id": projet.id, "stage_id": projet.type_ids[1].id, "date_deadline": "2026-09-30 17:00:00",
     "user_ids": [(6, 0, [comptes[login].id])], "description": f"<p>{texte}</p>"}
    for nom, login, texte in (
        ("Action 1 - Accord de la direction au-delà de 10 % de remise", "s.adou",
         "Cause : remises accordées sans contrôle. Depuis le 1er juillet 2026. Indicateur : remise moyenne."),
        ("Action 2 - Relancer chaque devis trois jours après l'envoi", "s.adou",
         "Cause : devis sans suite. Depuis le 1er juillet 2026. Indicateur : taux de transformation."),
        ("Action 3 - Second chauffeur-livreur", "i.fofana",
         "Cause : livraisons en retard. Depuis le 1er juillet 2026. Coût : 450 000 FCFA par mois. "
         "Indicateur : taux de retard."),
    )
])

Article = env["knowledge.article"]  # noqa: F821
Article.create({
    "name": "Fiches des indicateurs", "internal_permission": "write",
    "body": "<h1>Fiches des indicateurs</h1>"
    "<p>Source : les devis et commandes de l'application Ventes, à la date de la commande. Avant : du 1er avril au 30 "
    "juin 2026. Après : du 1er juillet au 30 septembre 2026. Les commandes étiquetées « Test », toutes au nom du "
    "« Client Test (formation) », ne comptent jamais.</p><ul>"
    "<li>Remise moyenne : total des remises ÷ total hors taxes avant remise, sur les commandes confirmées. "
    "Responsable : Nadia Kacou.</li>"
    "<li>Taux de transformation : commandes confirmées ÷ (commandes confirmées + devis annulés). Les devis encore "
    "ouverts ne comptent pas. Responsable : Solange Adou.</li>"
    "<li>Taux de retard : commandes confirmées étiquetées « Livrée en retard » ÷ commandes confirmées. Zone : l'équipe "
    "commerciale. Responsable : Ismaël Fofana.</li></ul>",
})
Article.create({
    "name": "Journal du trimestre", "internal_permission": "write",
    "body": "<h1>Journal du trimestre</h1><ul>"
    "<li>30 juin : fin du Chantier Hôtel du Centre, notre plus gros client de l'intérieur.</li>"
    "<li>1er juillet : les trois actions démarrent. Aucun changement de tarif ni de gamme.</li>"
    "<li>1er juillet : le second chauffeur prend la route, sur les deux zones.</li>"
    "<li>30 septembre, Solange Adou : « Six commandes de plus qu'au trimestre précédent : les relances marchent. »</li>"
    "<li>30 septembre, Ismaël Fofana : « Les retards ont fondu grâce au second chauffeur. Embauchons-en un troisième. »"
    "</li></ul>",
})
env.cr.commit()  # noqa: F821
