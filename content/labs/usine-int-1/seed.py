# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
from datetime import datetime

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {"name": "Plasturgie de Gonzagueville", "street": "Route de Bassam", "city": "Abidjan", "country_id": ci.id}
)
env["res.config.settings"].create({"group_mrp_routings": True}).execute()  # noqa: F821

journee = company.resource_calendar_id
journee.name = "Journée (40 h)"


def calendrier(name, plages):
    presences = [
        (0, 0, {"name": name, "dayofweek": str(jour), "hour_from": debut, "hour_to": fin,
                "day_period": "morning" if debut < 12 else "afternoon"})
        for jour, debut, fin in plages
    ]
    return env["resource.calendar"].create({"name": name, "attendance_ids": [(5, 0, 0), *presences]})  # noqa: F821


calendrier("Atelier, deux équipes (80 h)", [(j, d, d + 8) for j in range(5) for d in (6, 14)])
partiel = calendrier("Temps partiel (24 h)", [(j, 6, 14) for j in range(3)])

equipe = env["hr.employee"].create(  # noqa: F821
    [
        {"name": "Awa Sarr", "resource_calendar_id": journee.id},
        {"name": "Boris Lago", "resource_calendar_id": journee.id},
        {"name": "Clarisse Ehui", "resource_calendar_id": journee.id},
        {"name": "Désiré Oulaï", "resource_calendar_id": partiel.id},
    ]
)
env["hr.employee"].create(  # noqa: F821
    [
        {"name": "Estelle Kragbé", "resource_calendar_id": journee.id},
        {"name": "Fabrice Zadi", "resource_calendar_id": journee.id},
    ]
)

Poste = env["mrp.workcenter"]  # noqa: F821
# Première erreur : l'injection suit les horaires de journée au lieu des deux équipes.
injection = Poste.create(
    {
        "name": "Injection",
        "code": "INJ",
        "time_efficiency": 90,
        "time_start": 30,
        "costs_hour": 25000,
        "resource_calendar_id": journee.id,
        "employee_ids": [(6, 0, equipe.ids)],
    }
)
anses = Poste.create({"name": "Pose des anses", "code": "ANS", "time_start": 5, "resource_calendar_id": journee.id})
emballage = Poste.create({"name": "Emballage", "code": "EMB", "time_start": 10, "resource_calendar_id": journee.id})


def article(name, code):
    return env["product.product"].create({"name": name, "default_code": code, "is_storable": True})  # noqa: F821


granules, anse = article("Granulés de polypropylène (kg)", "GRANULE"), article("Anse métallique", "ANSE")
seau, bassine = article("Seau 10 litres", "SEAU"), article("Bassine 20 litres", "BASSINE")


def nomenclature(produit, composants, operations):
    return env["mrp.bom"].create(  # noqa: F821
        {
            "product_tmpl_id": produit.product_tmpl_id.id,
            "product_qty": 100,
            "bom_line_ids": [(0, 0, {"product_id": p.id, "product_qty": q}) for p, q in composants],
            "operation_ids": [
                (0, 0, {"name": n, "workcenter_id": poste.id, "time_cycle_manual": m, "sequence": i})
                for i, (n, poste, m) in enumerate(operations, 1)
            ],
        }
    )


recettes = {
    seau: nomenclature(
        seau,
        [(granules, 45), (anse, 100)],
        [("Injecter", injection, 100), ("Poser les anses", anses, 40), ("Emballer", emballage, 30)],
    ),
    # Deuxième erreur : 16 minutes saisies au lieu de 160 pour 100 bassines.
    bassine: nomenclature(
        bassine, [(granules, 80)], [("Injecter", injection, 16), ("Emballer", emballage, 45)]
    ),
}

# Troisième erreur : CMD-103 a été saisie deux fois.
COMMANDES = [
    ("CMD-101", seau, 1200),
    ("CMD-102", bassine, 600),
    ("CMD-103", seau, 800),
    ("CMD-104", bassine, 500),
    ("CMD-103", seau, 800),
    ("CMD-105", seau, 600),
]
for origine, produit, quantite in COMMANDES:
    env["mrp.production"].create(  # noqa: F821
        {
            "product_id": produit.id,
            "bom_id": recettes[produit].id,
            "product_qty": quantite,
            "origin": origine,
            "date_start": datetime(2027, 1, 11, 6, 0),
        }
    ).action_confirm()
env.cr.commit()  # noqa: F821
