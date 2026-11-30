"""Correcteur crm-deb-1 (exécuté par l'API, hors du lab)."""

ALL = {"context": {"active_test": False}}


def _lead(ctx, name):
    rows = ctx.odoo.search_read(
        "crm.lead",
        [("name", "ilike", name)],
        ["id", "name", "type", "active", "partner_id", "lost_reason_id", "probability", "stage_id"],
        context=ALL["context"],
    )
    return rows[0] if rows else None


def pistes_activees(ctx):
    ok = ctx.odoo.call("res.users", "has_group", ids=[2], group_ext_id="crm.group_use_lead")
    if not ok:
        return False, "Les pistes ne sont pas activées (CRM > Configuration > Paramètres > Pistes)."
    return True, "Pistes activées."


def etape_negociation(ctx):
    stages = ctx.odoo.search_read("crm.stage", [("name", "ilike", "négociation")], ["name", "sequence", "is_won"])
    if not stages:
        return False, "Aucune étape « Négociation » dans le pipeline."
    all_stages = ctx.odoo.search_read("crm.stage", [], ["name", "sequence", "is_won"], order="sequence, id")
    names = [s["name"] for s in all_stages]
    idx = next(i for i, s in enumerate(all_stages) if "gociation" in s["name"])
    won = [i for i, s in enumerate(all_stages) if s["is_won"]]
    if won and idx > won[0]:
        return False, f"L'étape Négociation doit venir avant l'étape gagnée (ordre actuel : {', '.join(names)})."
    if stages[0]["is_won"]:
        return False, "L'étape Négociation ne doit pas être l'étape « gagnée »."
    return True, "Étape Négociation présente avant « Gagné »."


def piste_convertie(ctx):
    lead = _lead(ctx, "Cabinet Kouassi - 10 fauteuils")
    if not lead:
        return False, "La piste du Cabinet Kouassi a disparu : elle devait être convertie, pas supprimée."
    if lead["type"] != "opportunity":
        return False, "La piste du Cabinet Kouassi n'est pas encore une opportunité."
    if not lead["partner_id"] or "kouassi" not in lead["partner_id"][1].lower():
        return False, "L'opportunité doit être rattachée à un client Cabinet Kouassi & Associés."
    return True, "Piste convertie en opportunité et rattachée au client."


def devis_cree(ctx):
    lead = _lead(ctx, "Hôtel Lagune")
    if not lead:
        return False, "Opportunité de l'Hôtel Lagune introuvable."
    orders = ctx.odoo.search_read("sale.order", [("opportunity_id", "=", lead["id"])], ["name", "state"])
    if not orders:
        return False, "Aucun devis rattaché à l'opportunité (bouton « Nouveau devis » sur la fiche)."
    return True, f"Devis {orders[0]['name']} créé depuis l'opportunité."


def opportunite_perdue(ctx):
    lead = _lead(ctx, "Clinique Riviera")
    if not lead:
        return False, "L'opportunité de la Clinique Riviera a été supprimée : il fallait la marquer perdue."
    if lead["active"] or not lead["lost_reason_id"]:
        return False, "L'opportunité n'est pas marquée perdue avec un motif."
    return True, "Opportunité perdue, motif renseigné, trace conservée."


def opportunite_reactivee(ctx):
    lead = _lead(ctx, "Maquis de Yopougon")
    if not lead:
        return False, "L'opportunité du Maquis de Yopougon a été supprimée."
    if not lead["active"] or lead["lost_reason_id"]:
        return False, "L'opportunité du Maquis de Yopougon est toujours perdue/archivée."
    return True, "Opportunité réactivée dans le pipeline."


def garde_conservation(ctx):
    for name in ("Cabinet Kouassi", "Hôtel Lagune", "Clinique Riviera", "Maquis de Yopougon"):
        if not _lead(ctx, name):
            return False, f"L'enregistrement « {name} » a été supprimé : ne supprimez jamais une affaire."
    return True, "Aucune affaire supprimée."


CHECKS = [
    ("pistes", "Gestion des pistes activée", pistes_activees),
    ("etape", "Étape Négociation avant Gagné", etape_negociation),
    ("conversion", "Piste du Cabinet Kouassi convertie et rattachée au client", piste_convertie),
    ("devis", "Devis créé depuis l'opportunité de l'Hôtel Lagune", devis_cree),
    ("perdue", "Opportunité Clinique Riviera perdue avec motif", opportunite_perdue),
    ("reactivee", "Opportunité du Maquis de Yopougon réactivée", opportunite_reactivee),
    ("garde-conservation", "Aucune affaire supprimée", garde_conservation),
]
