# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Les dates sont fixes : mars et juin 2027.
from datetime import datetime

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Cartonnages de la Mé", "street": "Route d'Alépé", "city": "Anyama", "country_id": ci.id})
# Opérations et postes de travail visibles pour tous les utilisateurs de l'atelier.
env["res.config.settings"].create({"group_mrp_routings": True}).execute()  # noqa: F821

Calendar = env["resource.calendar"]  # noqa: F821
Arret = env["resource.calendar.leaves"]  # noqa: F821
Poste = env["mrp.workcenter"]  # noqa: F821
Ordre = env["mrp.production"]  # noqa: F821


def horaire(nom, plages):
    """Du lundi au vendredi, avec les mêmes plages chaque jour."""
    return Calendar.create(
        {
            "name": nom,
            "tz": "Africa/Abidjan",
            "attendance_ids": [(5, 0, 0)]
            + [
                (0, 0, {"name": periode, "dayofweek": str(j), "hour_from": h1, "hour_to": h2, "day_period": periode})
                for j in range(5)
                for periode, h1, h2 in plages
            ],
        }
    )


jour = horaire("Atelier : journée, 40 h", [("morning", 7, 12), ("afternoon", 13, 16)])
double = horaire("Atelier : deux équipes, 80 h", [("morning", 6, 14), ("afternoon", 14, 22)])


def poste(nom, code, calendrier, **valeurs):
    nouveau = Poste.create({"name": nom, "code": code, "resource_calendar_id": calendrier.id, **valeurs})
    nouveau.resource_id.tz = "Africa/Abidjan"
    return nouveau


onduleuse = poste("Onduleuse", "OND", jour, time_start=30, costs_hour=18000)
decoupe = poste("Découpe", "DEC", jour, time_efficiency=80, costs_hour=9000)
collage = poste("Collage", "COL", double, costs_hour=7500)
essai = poste("Poste d'essai", "ESS", jour)

papier = env["product.product"].create({"name": "Papier kraft (kg)", "type": "consu"})  # noqa: F821


def article(nom, operations):
    produit = env["product.product"].create({"name": nom, "type": "consu", "is_storable": True})  # noqa: F821
    env["mrp.bom"].create(  # noqa: F821
        {
            "product_tmpl_id": produit.product_tmpl_id.id,
            "product_qty": 1,
            "bom_line_ids": [(0, 0, {"product_id": papier.id, "product_qty": 0.5})],
            "operation_ids": [
                (0, 0, {"name": n, "workcenter_id": p.id, "time_mode": "manual", "time_cycle_manual": minutes})
                for n, p, minutes in operations
            ],
        }
    )
    return produit


caisse = article(
    "Caisse carton 40 x 30",
    [("Onduler", onduleuse, 0.5), ("Découper", decoupe, 0.6), ("Coller", collage, 0.9)],
)
temoin = article("Caisse témoin", [("Essayer", essai, 1.0)])


def ordre(origine, quantite, debut, produit=caisse, confirmer=True):
    nouveau = Ordre.create(
        {"product_id": produit.id, "product_qty": quantite, "date_start": debut, "origin": origine}
    )
    if confirmer:
        nouveau.action_confirm()
    return nouveau


# Semaine du 8 mars : deux ordres à faire, un annulé, un terminé, un brouillon.
ordre("Commande 101", 2400, datetime(2027, 3, 8, 7))
entame = ordre("Commande 102", 800, datetime(2027, 3, 10, 7))
entame.workorder_ids[0].button_finish()
ordre("Commande 103", 3000, datetime(2027, 3, 9, 7)).action_cancel()
termine = ordre("Commande 104", 600, datetime(2027, 3, 8, 7))
termine.qty_producing = 600
termine.move_raw_ids.picked = True
termine.with_context(skip_backorder=True, skip_consumption=True).button_mark_done()
ordre("Commande 105", 1000, datetime(2027, 3, 11, 7), confirmer=False)
# Semaine du 15 mars : la découpe est déjà planifiée (une réservation du poste, pas un arrêt).
planifie = ordre("Commande 106", 2400, datetime(2027, 3, 15, 7))
planifie.workorder_ids[1].date_start = datetime(2027, 3, 16, 7)
# Semaine du 22 mars : l'onduleuse est fermée toute la semaine.
ordre("Commande 107", 1200, datetime(2027, 3, 22, 7))
# Réservé au correcteur.
ordre("Essai du correcteur", 600, datetime(2027, 6, 8, 7), produit=temoin)
env.flush_all()  # noqa: F821
# Terminer une opération ramène l'ordre à la date du jour : on remet la semaine du 8 mars, pour un état initial fixe.
for table, cle in (("mrp_production", "id"), ("mrp_workorder", "production_id")):
    champ = "date_start" if table == "mrp_production" else "production_date"
    env.cr.execute(  # noqa: F821
        f"UPDATE {table} SET {champ} = '2027-03-10 07:00:00' WHERE {cle} IN %s", [(entame.id, termine.id)]
    )
env.invalidate_all()  # noqa: F821


def arret(nom, debut, fin, machine=None):
    Arret.create(
        {
            "name": nom,
            "date_from": debut,
            "date_to": fin,
            "time_type": "leave",
            "company_id": company.id,
            "calendar_id": machine.resource_calendar_id.id if machine else False,
            "resource_id": machine.resource_id.id if machine else False,
        }
    )


arret("Inventaire : atelier fermé", datetime(2027, 3, 12), datetime(2027, 3, 12, 23, 59, 59))
arret("Découpe : changement des lames", datetime(2027, 3, 17), datetime(2027, 3, 17, 23, 59, 59), decoupe)
arret("Onduleuse : révision annuelle", datetime(2027, 3, 22), datetime(2027, 3, 26, 23, 59, 59), onduleuse)
env.cr.commit()  # noqa: F821
