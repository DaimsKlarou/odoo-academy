"""Bonne correction de pilotage-ava-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

Pièges voulus : voir l'en-tête de check.py.
"""

NOTE = """
<h1>Note de cadrage</h1>
<h2>Besoin</h2>
<p>Les planteurs attendent 15 jours leur paiement et livrent ailleurs. Le stock des trois magasins est mal connu.</p>
<h2>Objectif</h2>
<p>Payer le planteur en 5 jours au plus après la pesée, contre 15 jours aujourd'hui.</p>
<h2>Périmètre</h2>
<ul><li>Fiches des planteurs, pesée, stock, vente, comptabilité</li><li>Formation des neuf utilisateurs</li>
<li>Paie des quatorze salariés</li></ul>
<h2>Hors périmètre</h2>
<ul><li>Boutique en ligne</li><li>Application mobile des collecteurs</li><li>Balances connectées</li></ul>
<h2>Budget</h2>
<p>Enveloppe votée TTC : 18 000 000 FCFA</p><p>Réserve : 1 800 000 FCFA</p>
<p>Budget du projet TTC : 16 048 000 FCFA</p><p>Reste disponible : 152 000 FCFA</p>
<h2>Planning</h2>
<p>Démarrage le 3 mai 2027, seize semaines de travail, puis deux semaines pour corriger.</p>
<p>Fin de recette : 23/08/2027</p><p>Mise en production : 06/09/2027</p>
<h2>Risques</h2>
<p>Coupures de réseau, doublons du fichier, subvention perdue, comptable peu disponible.</p>
<h2>Rôles</h2>
<ul><li>Rokia Bamba décide.</li><li>Firmin Assalé valide les soldes.</li></ul>
<p>Propriétaire des données planteurs : Estelle Gnagne</p>
"""
RISQUES = (
    ("Le réseau coupe au magasin n° 2", "l.coulibaly", "2027-07-15", "Seconde connexion testée et ticket papier prêt."),
    ("Des planteurs en double dans le fichier", "e.gnagne", "2027-06-30", "Fusionner les doublons avant la reprise."),
    ("La subvention est perdue après le 30 septembre", "r.bamba", "2027-08-30", "Point de date à chaque comité."),
    ("Le comptable n'est là que deux jours par semaine", "f.assale", "2027-05-31", "Réserver ses jours à l'avance."),
)


def _id(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"])[0]["id"]


def solve(odoo):
    projet = _id(odoo, "project.project", [("name", "=", "Projet Odoo - Les Trois Semences")])
    tags = {t["name"]: t["id"] for t in odoo.search_read("project.tags", [], ["name"])}
    for tache in odoo.search_read("project.task", [("project_id", "=", projet)], ["name"]):
        nom = "Dans le périmètre" if tache["name"][:3] <= "B07" else "Hors périmètre"
        odoo.call("project.task", "write", ids=[tache["id"]], vals={"tag_ids": [(6, 0, [tags[nom]])]})
    odoo.call("project.project", "write", ids=[projet], vals={"date_start": "2027-05-03", "date": "2027-09-06"})
    odoo.call("project.milestone", "create", vals_list=[
        {"name": "Fin de recette", "deadline": "2027-08-23", "project_id": projet},
        {"name": "Mise en production", "deadline": "2027-09-06", "project_id": projet},
    ])
    odoo.call("project.task", "create", vals_list=[
        {"name": nom, "project_id": projet, "tag_ids": [(6, 0, [tags["Risque"]])], "date_deadline": echeance,
         "user_ids": [(6, 0, [_id(odoo, "res.users", [("login", "=", login)])])], "description": f"<p>{parade}</p>"}
        for nom, login, echeance, parade in RISQUES
    ])
    odoo.call("knowledge.article", "create", vals_list=[
        {"name": "Note de cadrage - Les Trois Semences", "body": NOTE, "internal_permission": "write"}])

    liste = _id(odoo, "knowledge.article", [("name", "=", "Liste des planteurs")])
    # Comme l'écran « Partager » : fermer l'accès par défaut (vous restez membre), puis inviter les deux personnes.
    odoo.call("knowledge.article", "set_internal_permission", ids=[liste], permission="none")
    membres = [("Estelle Gnagne", "write"), ("Rokia Bamba", "read")]
    odoo.call("knowledge.article", "write", ids=[liste], vals={"article_member_ids": [
        (0, 0, {"partner_id": _id(odoo, "res.partner", [("name", "=", nom)]), "permission": droit})
        for nom, droit in membres
    ]})
