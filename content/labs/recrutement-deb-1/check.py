"""Correcteur du lab recrutement-deb-1 (exécuté par l'API, hors du lab)."""

NOMS = {"aicha": "Aïcha Soro", "kevin": "Kévin Brou", "mariam": "Mariam Cissé"}


def _applicant(ctx, key, fields=None):
    rows = ctx.odoo.search_read(
        "hr.applicant",
        [("partner_name", "=", NOMS[key]), ("active", "in", [True, False])],
        fields or ["id", "job_id", "stage_id", "active", "refuse_reason_id", "employee_id", "application_status"],
        context={"active_test": False},
    )
    return rows[0] if rows else None


def _job(ctx):
    jobs = ctx.odoo.search_read(
        "hr.job", [("name", "ilike", "comptable fournisseurs")], ["id", "department_id", "no_of_recruitment", "no_of_hired_employee"]
    )
    return jobs[0] if jobs else None


def _stage_sequence(ctx, stage_id):
    return ctx.odoo.search_read("hr.recruitment.stage", [("id", "=", stage_id)], ["sequence"])[0]["sequence"]


def poste_ouvert(ctx):
    job = _job(ctx)
    if not job:
        return False, "Aucun poste « Comptable fournisseurs » n'existe encore."
    if not job["department_id"] or "administration" not in job["department_id"][1].lower():
        return False, "Le poste doit appartenir au département Administration."
    # La cible diminue d'une unité à chaque embauche : un poste déjà pourvu reste valable.
    if job["no_of_recruitment"] < 1 and job["no_of_hired_employee"] < 1:
        return False, "Le poste doit avoir un objectif d'au moins 1 recrutement."
    return True, "Poste « Comptable fournisseurs » ouvert dans l'Administration."


def candidatures_rattachees(ctx):
    job = _job(ctx)
    if not job:
        return False, "Il faut d'abord ouvrir le poste."
    for key in NOMS:
        app = _applicant(ctx, key)
        if not app or not app["job_id"] or app["job_id"][0] != job["id"]:
            return False, f"La candidature de {NOMS[key]} n'est pas rattachée au poste."
    return True, "Les trois candidatures sont rattachées au poste."


def aicha_proposition(ctx):
    app = _applicant(ctx, "aicha")
    if not app or not app["stage_id"]:
        return False, "Aïcha Soro n'a pas encore d'étape : elle n'a pas avancé dans le pipeline."
    ref = ctx.odoo.search_read("hr.recruitment.stage", [("name", "in", ["Contract Proposal", "Proposition de contrat"])], ["sequence"])
    threshold = min((r["sequence"] for r in ref), default=4)
    if _stage_sequence(ctx, app["stage_id"][0]) < threshold:
        return False, "Aïcha Soro n'est pas encore à l'étape « Proposition de contrat » (ou au-delà)."
    return True, "Aïcha Soro est à la proposition de contrat ou au-delà."


def kevin_refuse(ctx):
    app = _applicant(ctx, "kevin")
    if not app:
        return False, "La candidature de Kévin Brou a été supprimée : sa trace est perdue. Il fallait la refuser."
    if not app["refuse_reason_id"]:
        return False, "Kévin Brou n'a pas de motif de refus."
    return True, "Kévin Brou refusé avec un motif, trace conservée."


def aicha_embauchee(ctx):
    app = _applicant(ctx, "aicha")
    if not app:
        return False, "Candidature d'Aïcha Soro introuvable."
    if not app["stage_id"]:
        return False, "Aïcha Soro n'a pas encore d'étape : elle n'est pas embauchée."
    stage = ctx.odoo.search_read("hr.recruitment.stage", [("id", "=", app["stage_id"][0])], ["hired_stage"])[0]
    if not stage["hired_stage"]:
        return False, "Aïcha Soro n'est pas à l'étape d'embauche (« Contrat signé »)."
    if not app["employee_id"]:
        return False, "Aucune fiche employé n'est créée pour Aïcha Soro."
    return True, "Aïcha Soro embauchée, fiche employé créée."


def garde_kevin_conserve(ctx):
    if not _applicant(ctx, "kevin"):
        return False, "La candidature de Kévin Brou a été supprimée."
    return True, "Candidature de Kévin Brou conservée."


def garde_mariam_intacte(ctx):
    app = _applicant(ctx, "mariam")
    if not app:
        return False, "La candidature de Mariam Cissé a été supprimée."
    if app["refuse_reason_id"] or not app["active"]:
        return False, "Mariam Cissé devait rester en réserve : elle a été refusée ou archivée."
    return True, "Mariam Cissé est restée en réserve."


CHECKS = [
    ("poste", "Poste « Comptable fournisseurs » ouvert", poste_ouvert),
    ("rattachement", "Trois candidatures rattachées au poste", candidatures_rattachees),
    ("proposition", "Aïcha Soro à la proposition de contrat", aicha_proposition),
    ("refus", "Kévin Brou refusé avec motif, non supprimé", kevin_refuse),
    ("embauche", "Aïcha Soro embauchée avec fiche employé", aicha_embauchee),
    ("garde-kevin", "Candidature de Kévin Brou conservée", garde_kevin_conserve),
    ("garde-mariam", "Mariam Cissé laissée en réserve", garde_mariam_intacte),
]
