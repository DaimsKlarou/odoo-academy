"""Bonne correction de analyse-ava-2 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

La vraie cause : les factures d'organismes partent sans numéro de prise en charge. L'organisme les renvoie et paie
trois à quatre mois après l'émission. 36 de ces 42 factures viennent du poste « Accueil soir ».
Le groupe témoin : les factures d'organismes du même âge (janvier à avril), avec numéro, sont presque toutes payées.

Pièges voulus : l'assistant compte en nombre (63 factures ouvertes de particuliers sur 113, soit 56 %), alors qu'elles
pèsent environ 5 % du montant ; un paiement de 1 250 000 FCFA jamais rapproché (Transit de la Baie) ; un tiers des
numéros manquants masqué par « À COMPLÉTER », invisible avec le filtre « non défini » ; un litige isolé de 3 400 000
FCFA (Ateliers du Terminal), réel mais unique ; les factures de juin, ouvertes parce qu'elles ne sont pas encore échues, d'où
la comparaison limitée à janvier-avril ; quelques dossiers complets en retard (la cause n'explique pas tout).

Après rapprochement : facturé 67 906 000, ouvert 23 259 000 (organismes 16 175 000, entreprises 5 950 000, particuliers
1 134 000). Délai : 23 259 000 / 67 906 000 x 181 = 62,0 jours. Sans numéro valable : 42 factures, dont 28 vides,
10 225 000 ouverts. Janvier à avril : 4 600 000 / 11 375 000 = 40,4 % impayés sans numéro, 875 000 / 20 525 000 = 4,3 %
avec.
"""

CHIFFRES = {
    "Créances ouvertes au 30/06/2026": "23 259 000 FCFA",
    "Délai de paiement global": "62 jours",
    "Part des organismes dans les créances": "69,5 %",
    "Part des particuliers dans les créances": "4,9 %",
    "Factures d'organismes sans numéro valable": "42",
    "Montant ouvert sans numéro valable": "10 225 000 FCFA",
    "Part impayée sans numéro valable": "40,4 %",
    "Part impayée avec numéro valable": "4,3 %",
    "Part du poste Accueil soir": "85,7 %",
    "Cause retenue": "les factures d'organismes partent sans numéro de prise en charge et nous sont renvoyées.",
}
TEXTES = {
    "Question": "Pourquoi nos paiements arrivent-ils trop tard, et que changer avant septembre ?",
    "Constat": "Les organismes portent l'essentiel des créances. Le litige des Ateliers du Terminal est isolé.",
    "Cause": "À âge égal, les factures sans numéro restent bien plus souvent impayées que les autres.",
    "Conséquence": "Une grande part de la trésorerie attendue est bloquée par des factures renvoyées.",
    "Recommandations": "Rendre le numéro de prise en charge obligatoire, renvoyer les factures corrigées, "
    "former le poste du soir.",
    "Vérification de l'assistant": "Le nombre est exact, la conclusion est fausse : "
    "les particuliers pèsent très peu en montant.",
    "Limites": "Les dates de renvoi par les organismes ne sont pas saisies dans Odoo.",
}
TACHES = (
    ("Bloquer toute facture d'organisme sans numéro de prise en charge", "resp.facturation", "2026-07-31"),
    ("Compléter et renvoyer les factures ouvertes sans numéro", "resp.accueil", "2026-07-15"),
    ("Suivre chaque mois la part de factures sans numéro", "direction.financiere", "2026-09-30"),
)


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def rapprocher(odoo):
    lignes = _ids(
        odoo,
        "account.move.line",
        [
            ("partner_id.name", "=", "Transit de la Baie"),
            ("account_id.account_type", "=", "asset_receivable"),
            ("parent_state", "=", "posted"),
            ("amount_residual", "in", [1250000, -1250000]),
        ],
    )
    odoo.call("account.move.line", "reconcile", ids=lignes)


def note(odoo, chiffres=None, textes=None, titre="Note de synthèse : créances au 30 juin 2026"):
    chiffres, textes = {**CHIFFRES, **(chiffres or {})}, {**TEXTES, **(textes or {})}
    corps = ""
    for nom, texte in textes.items():
        corps += f"<h2>{nom}</h2><p>{texte}</p>"
        if nom == "Constat":
            corps += "".join(f"<p>{k} : {v}</p>" for k, v in chiffres.items())
    odoo.call("knowledge.article", "create", vals_list=[{"name": titre, "body": corps}])


def plan(odoo, taches=TACHES):
    [projet] = _ids(odoo, "project.project", [("name", "=like", "Plan d'action%")])
    for nom, login, limite in taches:
        assignes = _ids(odoo, "res.users", [("login", "=", login)])
        odoo.call(
            "project.task",
            "create",
            vals_list=[
                {
                    "name": nom,
                    "project_id": projet,
                    "user_ids": [[6, 0, assignes]],
                    "date_deadline": limite,
                    "description": "<p>Cause : numéro de prise en charge absent.</p><p>Indicateur : moins de 5 %.</p>",
                }
            ],
        )


def solve(odoo):
    rapprocher(odoo)
    note(odoo)
    plan(odoo)
