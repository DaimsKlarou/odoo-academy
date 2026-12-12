"""Bonne correction de gestion-projet-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""

import datetime

PROJET = "Déploiement Odoo — Les Délices de Marcory"
ANALYSE = {
    "Devis, confirmation et facturation": ["Fit"],
    "TVA à 18 % et prix grossiste": ["Fit"],
    "Commission des commerciaux": ["Gap", "Indispensable au démarrage"],
    "Suivi GPS des livreurs": ["Gap", "Plus tard"],
    "Congés des employés": ["Fit"],
    "Factures à notre image": ["Fit"],
    "Prix d'achat réservés": ["Fit"],
    "SMS aux clients": ["Gap", "Souhaitable"],
}


def solve(odoo):
    tags = {t["name"]: t["id"] for t in odoo.search_read("project.tags", [], ["name"])}
    project = odoo.search_read("project.project", [("name", "=", PROJET)], ["id", "date"])[0]
    for name, labels in ANALYSE.items():
        task = odoo.search_read("project.task", [("project_id", "=", project["id"]), ("name", "=", name)], ["id"])[0]
        odoo.call("project.task", "write", ids=[task["id"]], vals={"tag_ids": [(6, 0, [tags[label] for label in labels])]})
    fin = datetime.date.fromisoformat(str(project["date"])[:10])
    admin = odoo.search_read("res.users", [("login", "=", "consultant")], ["id"])[0]
    odoo.call(
        "project.task",
        "create",
        vals_list=[
            {
                "name": "Recette utilisateurs",
                "project_id": project["id"],
                "user_ids": [(6, 0, [admin["id"]])],
                "date_deadline": (fin - datetime.timedelta(days=21)).isoformat(),
            }
        ],
    )
