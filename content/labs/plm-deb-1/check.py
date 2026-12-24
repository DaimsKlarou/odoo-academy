"""Correcteur du lab plm-deb-1 (exécuté par l'API, hors du lab).

Attendu : une validation obligatoire qui bloque vraiment (avant la dernière étape), un ordre de modification terminé et
validé en chemin, le Bureau Lagune en version 2 (4 pieds en métal, 20 vis, 40 minutes), l'ancienne version archivée et
intacte, la commande 2043 (10 bureaux) sur la version 2, les commandes 2041 et 2042 sur la version 1.
"""

BUREAU = "Bureau Lagune"
V1 = {"Plateau iroko 140 x 70": 1, "Pied en bois": 4, "Vis à bois 6 x 60": 16}
V2 = {"Plateau iroko 140 x 70": 1, "Pied en métal": 4, "Vis à bois 6 x 60": 20}
TABLE = {"Plateau iroko 140 x 70": 1, "Pied en bois": 4, "Vis à bois 6 x 60": 12}
TOUT = {"active_test": False}


def _noms(ctx, model, ids):
    return {r["id"]: r["name"] for r in ctx.odoo.search_read(model, [("id", "in", ids)], ["name"], context=TOUT)}


def _composants(ctx, model, domaine, champ):
    """{article: quantité} pour des lignes de nomenclature ou des besoins d'un ordre."""
    lignes = ctx.odoo.search_read(model, domaine, ["product_id", champ])
    noms = _noms(ctx, "product.product", [x["product_id"][0] for x in lignes])
    total = {}
    for ligne in lignes:
        nom = noms[ligne["product_id"][0]]
        total[nom] = total.get(nom, 0) + ligne[champ]
    return {nom: round(q, 2) for nom, q in total.items() if q}


def _nomenclatures(ctx, produit):
    return ctx.odoo.search_read(
        "mrp.bom",
        [("product_tmpl_id.name", "=", produit)],
        ["version", "active", "previous_bom_id", "product_qty"],
        order="version, id",
        context=TOUT,
    )


def _lignes(ctx, bom):
    trouve = _composants(ctx, "mrp.bom.line", [("bom_id", "=", bom["id"])], "product_qty")
    return {nom: q / (bom["product_qty"] or 1) for nom, q in trouve.items()}


def _modification(ctx):
    """L'ordre de modification appliqué au bureau (le plus récent), ou None."""
    rows = ctx.odoo.search_read(
        "mrp.eco",
        [("product_tmpl_id.name", "=", BUREAU), ("type", "=", "bom"), ("state", "=", "done")],
        ["new_bom_id", "approval_ids"],
        order="id desc",
        limit=1,
        context=TOUT,
    )
    return rows[0] if rows else None


def circuit(ctx):
    etapes = ctx.odoo.search_read(
        "mrp.eco.stage", [], ["type_ids", "allow_apply_change", "final_stage"], order="sequence, id"
    )
    modeles = ctx.odoo.search_read(
        "mrp.eco.approval.template", [("approval_type", "=", "mandatory")], ["stage_id", "user_ids"]
    )
    bloquantes = {m["stage_id"][0] for m in modeles if m["user_ids"]}
    if not bloquantes:
        return False, "Aucune étape n'exige de validation."
    for type_modif in ctx.odoo.search_read("mrp.eco.type", [], ["name"]):
        rangs = [e for e in etapes if type_modif["id"] in e["type_ids"]]
        finale = next((i for i, e in enumerate(rangs) if e["final_stage"]), None)
        for i, etape in enumerate(rangs):
            if not etape["allow_apply_change"]:
                continue
            avant = any(e["id"] in bloquantes for e in rangs[:i])
            # Sur l'étape elle-même, la validation ne bloque que si l'application fait encore avancer l'ordre.
            sur_place = etape["id"] in bloquantes and finale is not None and finale > i
            if not (avant or sur_place):
                return False, (
                    "Une modification peut encore s'appliquer sans accord : à quel moment du circuit la validation "
                    "est-elle demandée ?"
                )
    return True, "La validation est demandée avant que la modification puisse s'appliquer."


def version(ctx):
    modification = _modification(ctx)
    if not modification or not modification["new_bom_id"]:
        return False, "Aucun ordre de modification de la nomenclature du Bureau Lagune n'est terminé."
    boms = _nomenclatures(ctx, BUREAU)
    actives = [b for b in boms if b["active"]]
    if len(actives) != 1 or actives[0]["id"] != modification["new_bom_id"][0]:
        return False, "La nomenclature en vigueur doit être celle de l'ordre de modification, et elle seule."
    if actives[0]["version"] != 2:
        return False, f"La nomenclature en vigueur porte la version {actives[0]['version']} : on attend la version 2."
    if _lignes(ctx, actives[0]) != V2:
        return False, "Les composants de la nouvelle version ne sont pas ceux demandés."
    operations = ctx.odoo.search_read("mrp.routing.workcenter", [("bom_id", "=", actives[0]["id"])], ["time_cycle"])
    if [round(o["time_cycle"]) for o in operations] != [40]:
        return False, "Le temps de montage de la nouvelle version n'est pas de 40 minutes."
    anciennes = [b for b in boms if b["version"] == 1]
    if len(anciennes) != 1 or _lignes(ctx, anciennes[0]) != V1:
        return False, "L'ancienne nomenclature a été modifiée : elle doit rester consultable telle qu'elle était."
    return True, "Le Bureau Lagune est en version 2, et la version 1 est archivée intacte."


def validation(ctx):
    modification = _modification(ctx)
    if not modification:
        return False, "Aucun ordre de modification terminé pour le Bureau Lagune."
    accords = ctx.odoo.search_read(
        "mrp.eco.approval",
        [("id", "in", modification["approval_ids"]), ("status", "=", "approved")],
        ["is_closed", "user_id"],
    )
    if not accords:
        return False, "L'ordre de modification a été appliqué sans aucune validation enregistrée."
    if not any(a["is_closed"] and a["user_id"] for a in accords):
        return False, "La validation a été donnée après l'application de la modification."
    return True, "La validation a été donnée avant l'application, et elle est tracée."


def document(ctx):
    restants = ctx.odoo.search_count(
        "ir.attachment",
        [("name", "ilike", "Plan de montage V1"), ("res_model", "in", ["product.template", "product.product"])],
    )
    visibles = ctx.odoo.search_count(
        "product.document",
        [("name", "ilike", "Plan de montage V1"), ("res_model", "in", ["product.template", "product.product"])],
    )
    if restants and visibles:
        return False, "Le « Plan de montage V1 » est encore proposé avec le bureau."
    traces = ctx.odoo.search_count(
        "product.document", [("name", "ilike", "Plan de montage V1"), ("res_model", "=", "mrp.eco")], context=TOUT
    )
    if not traces:
        return False, "L'ancien plan a disparu : l'ordre de modification n'en garde aucune trace."
    return True, "L'ancien plan n'est plus proposé, et l'ordre de modification en garde la trace."


def _ordres(ctx, domaine):
    return ctx.odoo.search_read(
        "mrp.production",
        [("product_id.name", "=", BUREAU), *domaine],
        ["origin", "state", "product_qty", "bom_id"],
        order="id",
    )


def nouvelle_commande(ctx):
    nouveaux = [
        o
        for o in _ordres(ctx, [("state", "not in", ("draft", "cancel"))])
        if o["origin"] not in ("Commande 2041", "Commande 2042")
    ]
    if not nouveaux:
        return False, "L'ordre de la commande 2043 n'existe pas, ou il n'est pas confirmé."
    if len(nouveaux) > 1 or nouveaux[0]["product_qty"] != 10:
        return False, "Il faut un seul nouvel ordre, de 10 bureaux."
    besoins = _composants(
        ctx,
        "stock.move",
        [("raw_material_production_id", "=", nouveaux[0]["id"]), ("state", "!=", "cancel")],
        "product_uom_qty",
    )
    if besoins != {nom: q * 10 for nom, q in V2.items()}:
        return False, "Le nouvel ordre ne demande pas les composants de la nouvelle version."
    return True, "La commande 2043 est lancée avec la nouvelle version."


def commandes_lancees(ctx):
    ordres = _ordres(ctx, [("origin", "in", ("Commande 2041", "Commande 2042"))])
    if len(ordres) != 2 or any(o["state"] == "cancel" for o in ordres):
        return False, "Les commandes 2041 et 2042 doivent aller à leur terme."
    versions = {b["id"]: b["version"] for b in _nomenclatures(ctx, BUREAU)}
    for ordre in ordres:
        besoins = _composants(
            ctx,
            "stock.move",
            [("raw_material_production_id", "=", ordre["id"]), ("state", "!=", "cancel")],
            "product_uom_qty",
        )
        attendu = {nom: q * ordre["product_qty"] for nom, q in V1.items()}
        if not ordre["bom_id"] or versions.get(ordre["bom_id"][0]) != 1 or besoins != attendu:
            return False, f"La {ordre['origin'].lower()} a changé : ses pieds en bois sont pourtant déjà découpés."
    return True, "Les commandes 2041 et 2042 gardent l'ancienne nomenclature."


def table_basse(ctx):
    actives = [b for b in _nomenclatures(ctx, "Table basse Ébrié") if b["active"]]
    if len(actives) != 1 or _lignes(ctx, actives[0]) != TABLE:
        return False, "La nomenclature de la Table basse Ébrié a changé : la demande ne la concerne pas."
    return True, "La Table basse Ébrié est intacte."


CHECKS = [
    ("circuit", "Aucune modification sans validation", circuit),
    ("version", "Bureau Lagune en version 2", version),
    ("validation", "Validation donnée avant l'application", validation),
    ("document", "Ancien plan retiré, trace gardée", document),
    ("commande-2043", "Commande 2043 sur la nouvelle version", nouvelle_commande),
    ("garde-ordres", "Commandes 2041 et 2042 inchangées", commandes_lancees),
    ("garde-table", "Table basse inchangée", table_basse),
]
