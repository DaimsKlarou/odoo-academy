"""Bonne correction de pilotage-ava-2 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

Les pièges voulus dans les données sont décrits en tête de check.py. Les chiffres sont recalculés ici depuis la base.
"""

PERIODES = {"avant": ("2026-04-01", "2026-07-01"), "après": ("2026-07-01", "2026-10-01")}


def _id(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"])[0]["id"]


def _mesures(odoo, periode, zone=None):
    debut, fin = PERIODES[periode]
    essai = _id(odoo, "crm.tag", [("name", "=", "Test")])
    domaine = [("date_order", ">=", debut), ("date_order", "<", fin), ("tag_ids", "not in", [essai])]
    if zone:
        domaine.append(("team_id.name", "=", zone))
    ventes = [v["id"] for v in odoo.search_read("sale.order", [*domaine, ("state", "=", "sale")], ["id"])]
    annules = odoo.search_count("sale.order", [*domaine, ("state", "=", "cancel")])
    retards = odoo.search_count("sale.order", [("id", "in", ventes), ("tag_ids.name", "=", "Livrée en retard")])
    champs = ["price_unit", "product_uom_qty", "discount"]
    lignes = odoo.search_read("sale.order.line", [("order_id", "in", ventes)], champs)
    brut = sum(x["price_unit"] * x["product_uom_qty"] for x in lignes)
    remises = sum(x["price_unit"] * x["product_uom_qty"] * x["discount"] / 100 for x in lignes)
    return {"brut": brut, "remise": 100 * remises / brut, "transfo": 100 * len(ventes) / (len(ventes) + annules),
            "retard": 100 * retards / len(ventes)}


def _pct(valeur):
    return f"{valeur:.1f} %".replace(".", ",")


def solve(odoo):
    lignes, tout = [], {p: _mesures(odoo, p) for p in PERIODES}
    for nom, cle in (("Remise moyenne", "remise"), ("Taux de transformation", "transfo"), ("Taux de retard", "retard")):
        lignes += [f"{nom} {p} : {_pct(tout[p][cle])}" for p in PERIODES]
    for zone in ("Abidjan", "Intérieur"):
        lignes += [f"Taux de retard {zone} {p} : {_pct(_mesures(odoo, p, zone)['retard'])}" for p in PERIODES]
    gain = (tout["avant"]["remise"] - tout["après"]["remise"]) / 100 * tout["après"]["brut"]
    lignes += [
        f"Gain de remise : {gain:,.0f} FCFA".replace(",", " "),
        "Conclusion action 1 : efficace. La remise baisse dans les deux zones.",
        "Conclusion action 2 : sans effet. Il y a plus de commandes parce qu'il y a plus de devis.",
        "Conclusion action 3 : effet non démontré. Chaque zone est stable ; le grand chantier de l'intérieur est fini.",
    ]
    odoo.call("knowledge.article", "create", vals_list=[{
        "name": "Bilan des actions - 3e trimestre 2026", "internal_permission": "write",
        "body": "<h1>Bilan des actions</h1>" + "".join(f"<p>{x}</p>" for x in lignes)}])

    comptes = {u["login"]: u for u in odoo.search_read("res.users", [], ["login", "partner_id"])}
    participants = [comptes[x]["partner_id"][0] for x in ("a.tanoh", "s.adou", "i.fofana", "n.kacou")]
    odoo.call("calendar.event", "create", vals_list=[{
        "name": "Comité de pilotage", "start": "2026-10-13 10:00:00", "stop": "2026-10-13 11:00:00",
        "partner_ids": [(6, 0, participants)],
        "description": "<ul><li>Bilan des trois actions</li><li>Faut-il un troisième chauffeur ?</li></ul>"}])

    projet = _id(odoo, "project.project", [("name", "=", "Plan d'action - 3e trimestre 2026")])
    suites = {1: {"state": "1_done"}, 2: {"state": "1_canceled"}, 3: {"date_deadline": "2026-11-30"}}
    for numero, valeurs in suites.items():
        tache = _id(odoo, "project.task", [("project_id", "=", projet), ("name", "=like", f"Action {numero} - %")])
        odoo.call("project.task", "write", ids=[tache], vals=valeurs)
    etiquette = _id(odoo, "project.tags", [("name", "=", "Décision")])
    odoo.call("project.task", "create", vals_list=[
        {"name": nom, "project_id": projet, "tag_ids": [(6, 0, [etiquette])], "date_deadline": date,
         "user_ids": [(6, 0, [comptes[login]["id"]])], "description": f"<p>Indicateur : {indicateur}</p>"}
        for nom, login, date, indicateur in (
            ("Garder l'accord de la direction au-delà de 10 % de remise", "n.kacou", "2026-10-31", "remise sous 8 %"),
            ("Demander la raison de chaque devis perdu", "s.adou", "2026-11-15", "raison notée sur 90 % des perdus"),
            ("Mesurer les retards par zone, sans nouvelle embauche", "i.fofana", "2026-11-30",
             "retards à l'intérieur sous 35 %"),
        )
    ])
    odoo.call("project.update", "create", vals_list=[{
        "name": "Comité de pilotage du 13 octobre 2026", "project_id": projet,
        "date": "2026-10-13", "status": "at_risk",
        "description": "<p>Action 1 : efficace. Action 2 : sans effet, annulée. Action 3 : effet non démontré.</p>"}])
