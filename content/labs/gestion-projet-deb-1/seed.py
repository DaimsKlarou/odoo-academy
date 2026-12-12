# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Les dates sont relatives au jour de construction de la base modèle.
import datetime

ci = env.ref("base.ci")  # noqa: F821
xof = env.ref("base.XOF")  # noqa: F821
xof.active = True

env.company.write(  # noqa: F821
    {
        "name": "Les Délices de Marcory",
        "street": "Rue du Canal, Marcory",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 21 26 27 28",
        "currency_id": xof.id,
    }
)

today = datetime.date.today()
project = env["project.project"].create(  # noqa: F821
    {
        "name": "Déploiement Odoo — Les Délices de Marcory",
        "date_start": today,
        "date": today + datetime.timedelta(days=90),  # mise en production
    }
)
stage = env["project.task.type"].create(  # noqa: F821
    {"name": "Besoins à qualifier", "sequence": 1, "project_ids": [(6, 0, [project.id])]}
)
env["project.task.type"].create(  # noqa: F821
    [
        {"name": "Qualifiés", "sequence": 2, "project_ids": [(6, 0, [project.id])]},
        {"name": "Recette", "sequence": 3, "project_ids": [(6, 0, [project.id])]},
    ]
)
env["project.tags"].create(  # noqa: F821
    [
        {"name": "Fit"},
        {"name": "Gap"},
        {"name": "Indispensable au démarrage"},
        {"name": "Souhaitable"},
        {"name": "Plus tard"},
    ]
)

besoins = [
    (
        "Devis, confirmation et facturation",
        "Nos commerciaux préparent un devis, le client l'accepte, nous le transformons en facture.",
    ),
    (
        "TVA à 18 % et prix grossiste",
        "TVA à 18 % sur les ventes locales, et un tarif réduit de 10 % pour nos clients grossistes.",
    ),
    (
        "Commission des commerciaux",
        "Chaque fin de mois, la commission est calculée selon notre barème : taux progressif par tranche de chiffre "
        "d'affaires ET par famille de produit, avec un plafond par commercial. Sans cela, la paie du premier mois "
        "après le lancement est bloquée.",
    ),
    (
        "Suivi GPS des livreurs",
        "Afficher sur la commande la position en direct du livreur, fournie par l'application d'un prestataire "
        "externe. Le directeur ne veut pas de cela avant six mois, après la saison des fêtes.",
    ),
    ("Congés des employés", "Les employés posent leurs congés, leur responsable les valide."),
    ("Factures à notre image", "Logo, RIB et mentions légales sur les factures imprimées."),
    ("Prix d'achat réservés", "Seuls les acheteurs voient les prix d'achat des produits."),
    (
        "SMS aux clients",
        "Envoyer un SMS à chaque étape de la commande via la passerelle de notre opérateur local (qui n'est pas "
        "proposée par Odoo). Ce serait bien d'ici la fin de l'année, mais le lancement peut s'en passer.",
    ),
]
env["project.task"].create(  # noqa: F821
    [
        {
            "name": name,
            "description": f"<p>{texte}</p>",
            "project_id": project.id,
            "stage_id": stage.id,
            "user_ids": [(6, 0, [])],
        }
        for name, texte in besoins
    ]
)
env.cr.commit()  # noqa: F821
