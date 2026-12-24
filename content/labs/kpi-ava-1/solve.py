"""Bonne correction de kpi-ava-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

Cinq indicateurs, un par orientation. Valeurs de novembre 2026 après les deux corrections (voir check.py) :
- I01 : 1 594 nuitées vendues ÷ 2 670 disponibles (5 chambres d'Assinie sont en travaux) ;
- I02 : 68 594 000 FCFA ÷ 1 594 ; I05 : 709 ÷ 1 594 ; I06 : 8 950 000 ÷ 1 594 ; I08 : 3 927 000 FCFA.
"""

NOVEMBRE = "('date', '>=', '2026-11-01 00:00:00'), ('date', '<=', '2026-11-30 23:59:59')"
VENDUES = f"('state', '=', 'sale'), ('product_id.name', '=', 'Nuitée vendue'), {NOVEMBRE}"

FICHES = {
    "I01": (
        "Taux d'occupation",
        "Part des nuitées disponibles qui ont été vendues dans le mois. Les nuitées offertes, les devis, les "
        "annulations et les chambres en travaux sont exclus.",
        "Nuitées vendues ÷ (chambres disponibles × jours du mois) × 100",
        "Ventes › Analyse › Ventes, favori « I01 »",
        "65 %, alerte sous 55 %",
        "Mme Solange Adou",
    ),
    "I02": (
        "Prix moyen d'une nuitée vendue",
        "Montant hors taxes rapporté en moyenne par une nuitée vendue, sans les repas ni les salles.",
        "Ventes de nuitées hors taxes ÷ nuitées vendues",
        "Ventes › Analyse › Ventes, favori « I02 »",
        "42 000 FCFA au moins",
        "M. Firmin Gbané",
    ),
    "I05": (
        "Part des réservations directes",
        "Part des nuitées vendues dont la source est « Réservation directe », donc sans agence.",
        "Nuitées vendues en direct ÷ nuitées vendues × 100",
        "Ventes › Analyse › Ventes, favori « I05 », groupé par source",
        "50 % au moins",
        "Mme Solange Adou",
    ),
    "I06": (
        "Coût de l'énergie par nuitée vendue",
        "Électricité et carburant des groupes, hors taxes, factures et avoirs comptabilisés. L'eau est exclue.",
        "Charges d'énergie hors taxes ÷ nuitées vendues",
        "Écritures comptables, comptes 605200 et 605300, favori « I06 »",
        "6 500 FCFA au plus",
        "M. Basile Tano",
    ),
    "I08": (
        "Factures échues et impayées",
        "Reste dû, toutes taxes comprises, sur les factures clients comptabilisées échues au dernier jour du mois.",
        "Somme des montants restant dus",
        "Comptabilité › Clients › Factures, favori « I08 »",
        "3 000 000 FCFA au plus",
        "Mme Odette Kassi",
    ),
}
FAVORIS = [
    ("I01 - Nuitées vendues, novembre 2026", "sale.report", f"[{VENDUES}]", {"group_by": ["team_id"]}),
    ("I02 - Ventes de nuitées, novembre 2026", "sale.report", f"[{VENDUES}]", {"group_by": ["team_id"]}),
    ("I05 - Nuitées par source, novembre 2026", "sale.report", f"[{VENDUES}]", {"group_by": ["source_id"]}),
    (
        "I06 - Énergie, novembre 2026",
        "account.move.line",
        "['&', '&', '&', ('parent_state', '=', 'posted'), ('account_id.code', 'in', ['605200', '605300']), "
        "('date', '>=', '2026-11-01'), ('date', '<=', '2026-11-30')]",
        {},
    ),
    (
        "I08 - Factures échues au 30/11/2026",
        "account.move",
        "['&', '&', '&', ('state', '=', 'posted'), ('move_type', '=', 'out_invoice'), "
        "('invoice_date_due', '<=', '2026-11-30'), ('amount_residual', '>', 0)]",
        {"group_by": ["team_id"]},
    ),
]
TABLEAU = """<h1>Tableau de bord du directeur</h1><p>Novembre 2026, chiffres lus après correction des données.</p>
<p>I01 - Taux d'occupation : 59,7 % - Objectif : 65 % - Non atteint - À surveiller : Assinie</p>
<p>I02 - Prix moyen d'une nuitée : 43 033 FCFA - Objectif : 42 000 FCFA - Atteint - À surveiller : Yamoussoukro</p>
<p>I05 - Part des réservations directes : 44,5 % - Objectif : 50 % - Non atteint - À surveiller : Plateau</p>
<p>I06 - Énergie par nuitée : 5 615 FCFA - Objectif : 6 500 FCFA - Atteint - À surveiller : Assinie</p>
<p>I08 - Factures échues : 3 927 000 FCFA - Objectif : 3 000 000 FCFA - Non atteint - À surveiller : Plateau</p>"""


def corriger(odoo):
    doubles = odoo.search_read("sale.order", [("client_order_ref", "=", "GRP-0447")], ["id"], order="id")
    odoo.call("sale.order", "action_cancel", ids=[doubles[-1]["id"]])
    [ligne] = odoo.search_read(
        "account.move.line",
        [
            ("name", "=", "Gasoil groupe électrogène, hôtel Assinie"),
            ("date", ">=", "2026-11-01"),
            ("date", "<=", "2026-11-30"),
            ("display_type", "=", "product"),
        ],
        ["id"],
    )
    [compte] = odoo.search_read("account.analytic.account", [("name", "=", "Palétuvia Assinie")], ["id"])
    odoo.call("account.move.line", "write", ids=[ligne["id"]], vals={"analytic_distribution": {str(compte["id"]): 100}})


def publier(odoo, fiches=None, favoris=None, tableau=TABLEAU, permission="read"):
    [moi] = odoo.search_read("res.users", [("login", "=", "consultant")], ["partner_id"])
    [racine] = odoo.call(
        "knowledge.article",
        "create",
        vals_list=[
            {
                "name": "Tableau de bord du directeur",
                "body": tableau,
                "internal_permission": permission,
                "article_member_ids": [[0, 0, {"partner_id": moi["partner_id"][0], "permission": "write"}]],
            }
        ],
    )
    for code, (nom, definition, formule, source, seuil, responsable) in (fiches or FICHES).items():
        corps = (
            f"<h1>{code} - {nom}</h1><p><b>Définition</b> : {definition}</p><p><b>Formule</b> : {formule}</p>"
            f"<p><b>Source</b> : {source}</p><p><b>Fréquence</b> : mensuelle, arrêtée le 5 du mois suivant</p>"
            f"<p><b>Seuil</b> : {seuil}</p><p><b>Responsable</b> : {responsable}</p>"
        )
        odoo.call(
            "knowledge.article",
            "create",
            vals_list=[{"name": f"{code} - {nom}", "parent_id": racine, "body": corps}],
        )
    for nom, modele, domaine, contexte in favoris or FAVORIS:
        odoo.call(
            "ir.filters",
            "create_filter",
            vals={"name": nom, "model_id": modele, "domain": domaine, "context": str(contexte), "user_ids": []},
        )


def solve(odoo):
    corriger(odoo)
    publier(odoo)
