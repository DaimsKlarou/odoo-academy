# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Les comptes n'ont pas de mot de passe.
ci = env.ref("base.ci")  # noqa: F821
env.company.write(  # noqa: F821
    {"name": "Coopérative Les Trois Semences", "street": "Route de Dabou", "city": "Songon", "country_id": ci.id}
)

interne = env.ref("base.group_user")  # noqa: F821
projet_user = env.ref("project.group_project_user")  # noqa: F821
Users = env["res.users"].with_context(no_reset_password=True)  # noqa: F821
comptes = {}
for login, nom, fonction in (
    ("r.bamba", "Rokia Bamba", "Présidente"),
    ("f.assale", "Firmin Assalé", "Comptable"),
    ("e.gnagne", "Estelle Gnagne", "Responsable des collectes"),
    ("l.coulibaly", "Lassina Coulibaly", "Magasinier"),
):
    comptes[login] = Users.create(
        {"name": nom, "login": login, "email": f"{login}@trois-semences.example",
         "group_ids": [(6, 0, [interne.id, projet_user.id])]}
    )
    comptes[login].partner_id.function = fonction

Tag = env["project.tags"]  # noqa: F821
for nom in ("Dans le périmètre", "Hors périmètre", "Risque"):
    Tag.create({"name": nom})
projet = env["project.project"].create(  # noqa: F821
    {
        "name": "Projet Odoo - Les Trois Semences",
        "user_id": comptes["r.bamba"].id,
        "allow_milestones": True,
        "type_ids": [(0, 0, {"name": nom, "sequence": i}) for i, nom in enumerate(("À étudier", "Décidé"), 1)],
    }
)
BESOINS = (
    ("B01 - Fiches des planteurs et de leurs parcelles", "Savoir qui livre, d'où, et à qui l'on doit de l'argent."),
    ("B02 - Pesée et achat de la récolte", "Un ticket de pesée par livraison, puis le montant dû au planteur."),
    ("B03 - Stock des trois magasins", "Connaître les sacs présents dans chaque magasin."),
    ("B04 - Vente aux acheteurs et facturation", "Contrats, livraisons et factures des acheteurs."),
    ("B05 - Comptabilité et paiements", "Payer les planteurs et tenir les comptes de la coopérative."),
    ("B06 - Formation des utilisateurs", "Former les neuf utilisateurs, magasin par magasin."),
    ("B07 - Paie des salariés", "Quatorze salariés. Un cabinet s'en charge aujourd'hui."),
    ("B08 - Boutique en ligne", "Vendre du riz et de l'attiéké aux particuliers."),
    ("B09 - Application mobile des collecteurs", "Saisir les livraisons au champ, même sans réseau."),
    ("B10 - Balances connectées", "Envoyer le poids directement dans Odoo."),
)
env["project.task"].create(  # noqa: F821
    [{"name": nom, "project_id": projet.id, "stage_id": projet.type_ids[0].id, "user_ids": [(5, 0, 0)],
      "description": f"<p>{texte}</p>"} for nom, texte in BESOINS]
)

Article = env["knowledge.article"]  # noqa: F821
dossier = Article.create(
    {"name": "Dossier de cadrage", "internal_permission": "write",
     "body": "<h1>Dossier de cadrage</h1><p>Six documents, du plus ancien au plus récent.</p>"}
)


def document(titre, *paragraphes):
    corps = "".join(p if p.startswith("<") else f"<p>{p}</p>" for p in paragraphes)
    Article.create({"name": titre, "parent_id": dossier.id, "body": f"<h1>{titre}</h1>{corps}"})


document(
    "1. Entretien avec la présidente (8 février 2027)",
    "« Je veux moderniser la coopérative. Les planteurs sont payés 15 jours après la pesée et ils vont livrer "
    "ailleurs. Il faudrait les payer en 48 heures. »",
    "« Pour le budget, disons 25 millions, tout compris. L'essentiel, c'est l'application mobile : j'en ai parlé à "
    "tout le monde. »",
    "« Il faut démarrer le 1er juillet, pour l'assemblée générale. »",
    "« Notre bailleur nous verse une subvention de 9 000 000 FCFA, à une condition : que le système soit en "
    "production au plus tard le 30 septembre 2027. Après cette date, elle est perdue. »",
)
document(
    "2. Entretien avec le comptable (10 février 2027)",
    "« Le plus simple serait de démarrer le 1er janvier 2028, avec le nouvel exercice. »",
    "« La paie dans Odoo m'aiderait. Ce n'est pas urgent : le cabinet peut continuer. La formation, en revanche, on "
    "peut la supprimer, les gens apprendront seuls. Cela paiera l'application mobile. »",
    "« Je ne suis à la coopérative que deux jours par semaine. Si le projet a besoin de moi tous les jours pour "
    "vérifier les soldes, il prendra du retard. »",
)
document(
    "3. Entretien avec la responsable des collectes (11 février 2027)",
    "« J'ai un fichier Excel de 1 240 lignes, mais nous n'avons qu'environ 1 050 planteurs. Certains sont écrits "
    "deux ou trois fois, avec des noms différents. Si on l'importe comme ça, on paiera des gens en double. »",
    "« Aujourd'hui tout le monde corrige le fichier. C'est pratique, mais personne ne sait qui a changé quoi. »",
    "« La liste avec les pièces d'identité et les téléphones est ouverte à tous les salariés. Un planteur s'en est "
    "plaint. »",
)
document(
    "4. Entretien avec le magasinier (12 février 2027)",
    "« Au magasin n° 2, le réseau coupe plusieurs fois par jour. Si la pesée dépend d'Internet, la file de camions "
    "s'arrête. »",
    "« Du 1er octobre au 31 janvier, c'est la grande récolte. Pendant cette période, on ne change rien, sinon on "
    "perd des sacs. »",
    "« Des balances connectées, ce serait bien. Les nôtres marchent encore. »",
)
document(
    "5. Proposition du prestataire (1er mars 2027)",
    "Tous les montants sont en FCFA, <strong>hors taxes</strong>. TVA applicable : 18 %.",
    "<ul><li>B01 Fiches des planteurs : 1 200 000</li><li>B02 Pesée et achat : 2 400 000</li>"
    "<li>B03 Stock des trois magasins : 1 800 000</li><li>B04 Vente et facturation : 1 500 000</li>"
    "<li>B05 Comptabilité et paiements : 2 100 000</li><li>B06 Formation : 1 100 000</li>"
    "<li>B07 Paie : 1 600 000</li><li>B08 Boutique en ligne : 2 200 000</li>"
    "<li>B09 Application mobile : 4 500 000</li><li>B10 Balances connectées : 3 000 000</li>"
    "<li>Licences et hébergement, première année, obligatoires : 1 900 000</li></ul>",
    "Planning : notre équipe est libre à partir du lundi 3 mai 2027. Les besoins B01 à B06 demandent 14 semaines, "
    "recette comprise. Chaque besoin ajouté allonge ce délai de 2 semaines. La recette se termine à la fin de ce "
    "délai.",
)
document(
    "6. Procès-verbal du conseil (12 mars 2027, signé)",
    "Le conseil a lu les entretiens et la proposition. Il décide :",
    "<ol><li>L'enveloppe votée est de 18 000 000 FCFA, toutes taxes comprises. Elle ne sera pas augmentée.</li>"
    "<li>Une réserve de 10 % de l'enveloppe est gardée pour les imprévus. Elle ne finance aucun besoin.</li>"
    "<li>Est indispensable ce qui permet de connaître le planteur, de peser, de stocker, de vendre et de payer, ainsi "
    "que la formation. Les licences et l'hébergement sont obligatoires.</li>"
    "<li>Si l'enveloppe le permet, on ajoute ensuite, dans cet ordre et sans sauter de rang : la paie, la boutique en "
    "ligne, l'application mobile, les balances. On s'arrête au premier besoin qui ne passe plus.</li>"
    "<li>L'objectif retenu : payer le planteur en 5 jours au plus après la pesée, contre 15 jours aujourd'hui.</li>"
    "<li>Il faut au moins deux semaines entre la fin de la recette et la mise en production. La subvention du bailleur "
    "ne doit pas être perdue, et rien ne change pendant la grande récolte.</li>"
    "<li>Estelle Gnagne est propriétaire des données des planteurs. La « Liste des planteurs » n'est ouverte qu'à "
    "elle, en modification, et à la présidente Rokia Bamba, au moins en lecture. Les autres salariés n'y ont plus "
    "accès.</li></ol>",
)
Article.create(
    {
        "name": "Liste des planteurs",
        "internal_permission": "write",
        "body": "<h1>Liste des planteurs</h1><p>Extrait du fichier. Données fictives.</p><ul>"
        "<li>Planteur 0001, Songon, pièce FICTIF-0001, téléphone 00 00 00 00 01</li>"
        "<li>Planteur 0002, Dabou, pièce FICTIF-0002, téléphone 00 00 00 00 02</li>"
        "<li>Planteur 0003, Songon, pièce FICTIF-0003, téléphone 00 00 00 00 03</li></ul>",
    }
)
env.cr.commit()  # noqa: F821
