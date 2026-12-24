"""Correcteur du lab fabrication-deb-2 (exécuté par l'API, hors du lab).

500 parpaings (21 sacs, 130 minutes) dont 12 au rebut ; 260 bordures sur 400, 140 à garder ; poste de la presse n° 2
bloqué pour panne et demande de maintenance ouverte ; les 300 pavés ne bougent pas.
"""

SOURCES = {"PAR-15": "Équipe du matin", "BOR-T2": "Chantier de l'école", "PAV-AUT": "Équipe de l'après-midi"}
OUVERTS = ("draft", "confirmed", "progress", "to_close")


def _ordres(ctx, code):
    return ctx.odoo.search_read(
        "mrp.production",
        [("product_id.default_code", "=", code)],
        ["name", "state", "product_qty", "qty_produced", "origin"],
        order="id",
    )


def _matin(ctx):
    rows = [o for o in _ordres(ctx, "PAR-15") if o["origin"] == SOURCES["PAR-15"]]
    return rows[0] if rows else None


def parpaings(ctx):
    ordre = _matin(ctx)
    if not ordre:
        return False, "L'ordre « Équipe du matin » a disparu."
    if ordre["state"] != "done":
        return False, "La production de l'équipe du matin n'est pas encore terminée dans Odoo."
    if round(ordre["qty_produced"]) != 500:
        return False, f"{ordre['qty_produced']:g} parpaings déclarés : relisez la quantité sortie de la presse."
    return True, "500 parpaings déclarés."


def ciment(ctx):
    ordre = _matin(ctx)
    if not ordre or ordre["state"] != "done":
        return False, "Terminez d'abord la production de l'équipe du matin."
    rows = ctx.odoo.search_read(
        "stock.move",
        [
            ("raw_material_production_id", "=", ordre["id"]),
            ("product_id.default_code", "=", "CIM-50"),
            ("state", "=", "done"),
            ("scrap_id", "=", False),
        ],
        ["quantity"],
    )
    total = sum(r["quantity"] for r in rows)
    if round(total, 2) != 21:
        return False, f"{total:g} sacs de ciment consommés : ce n'est pas le chiffre de la feuille d'atelier."
    return True, "21 sacs de ciment consommés."


def duree(ctx):
    ordre = _matin(ctx)
    if not ordre:
        return False, "L'ordre « Équipe du matin » a disparu."
    rows = ctx.odoo.search_read("mrp.workorder", [("production_id", "=", ordre["id"])], ["duration", "state"])
    total = sum(r["duration"] for r in rows)
    if abs(total - 130) > 1:
        return False, f"Le moulage de l'équipe du matin compte {total:.0f} minutes réelles, pas celles de la feuille."
    return True, "130 minutes de moulage enregistrées."


def casse(ctx):
    rows = ctx.odoo.search_read(
        "stock.scrap",
        [("product_id.default_code", "=", "PAR-15"), ("state", "=", "done")],
        ["scrap_qty", "production_id"],
    )
    if not rows:
        return False, "Aucune perte de parpaings validée : la casse est encore comptée en stock."
    ordre = _matin(ctx)
    lies = [r for r in rows if ordre and r["production_id"] and r["production_id"][0] == ordre["id"]]
    if len(lies) != len(rows):
        return False, "Une perte de parpaings n'est pas rattachée à l'ordre qui les a produits."
    total = sum(r["scrap_qty"] for r in rows)
    if total != 12:
        return False, f"{total:g} parpaings déclarés perdus : la feuille donne un autre chiffre."
    return True, "12 parpaings perdus, rattachés à leur ordre."


def bordures(ctx):
    rows = _ordres(ctx, "BOR-T2")
    faites = round(sum(o["qty_produced"] for o in rows if o["state"] == "done"))
    reste = round(sum(o["product_qty"] for o in rows if o["state"] in OUVERTS))
    if not faites:
        return False, "Aucune bordure n'est encore déclarée terminée."
    if faites != 260:
        return False, f"{faites} bordures déclarées : la feuille donne un autre chiffre."
    if reste != 140:
        return False, f"{reste} bordures restent à produire dans Odoo : l'équipe de demain ne trouvera pas son travail."
    return True, "260 bordures faites, 140 restent à produire."


def panne(ctx):
    rows = ctx.odoo.search_read(
        "mrp.workcenter.productivity",
        [("workcenter_id.code", "=", "PR2"), ("date_end", "=", False)],
        ["loss_id", "loss_type"],
    )
    arrets = [r for r in rows if r["loss_type"] not in ("productive", "performance")]
    if not arrets:
        return False, "Le poste de la presse n° 2 accepte encore du travail."
    motif = ctx.odoo.search_read(
        "ir.model.data", [("module", "=", "mrp"), ("name", "=", "block_reason1")], ["res_id"]
    )
    if motif and all(r["loss_id"][0] != motif[0]["res_id"] for r in arrets):
        return False, "Le poste est arrêté, mais le motif choisi ne dit pas que la machine est en panne."
    return True, "Poste de la presse n° 2 arrêté pour panne."


def demande(ctx):
    rows = ctx.odoo.search_read(
        "maintenance.request",
        [("archive", "=", False)],
        ["equipment_id", "workcenter_id", "maintenance_type", "stage_id"],
    )
    if not rows:
        return False, "Le mécanicien n'a reçu aucune demande."
    ouvertes = {s["id"] for s in ctx.odoo.search_read("maintenance.stage", [("done", "=", False)], ["name"])}
    presse2 = [r for r in rows if "n° 2" in f"{r['equipment_id']} {r['workcenter_id']}"]
    if not presse2:
        return False, "La demande ne porte pas sur la presse n° 2."
    if not any(r["stage_id"] and r["stage_id"][0] in ouvertes for r in presse2):
        return False, "La demande est déjà close : la presse n'est pourtant pas réparée."
    if not any(r["maintenance_type"] == "corrective" for r in presse2):
        return False, "Le type de la demande annonce un entretien prévu à l'avance, pas une réparation."
    return True, "Demande de réparation transmise pour la presse n° 2."


def paves(ctx):
    rows = _ordres(ctx, "PAV-AUT")
    if len(rows) != 1 or rows[0]["state"] != "confirmed" or round(rows[0]["product_qty"]) != 300:
        return False, "L'ordre des 300 pavés a été modifié : il devait attendre la réparation."
    return True, "Les 300 pavés attendent la réparation."


def conservation(ctx):
    for code, source in SOURCES.items():
        rows = [o for o in _ordres(ctx, code) if o["origin"] == source]
        if not rows or any(o["state"] == "cancel" for o in rows):
            return False, f"Un ordre de fabrication « {source} » a été annulé ou supprimé."
    return True, "Aucun ordre annulé ni supprimé."


CHECKS = [
    ("parpaings", "500 parpaings déclarés", parpaings),
    ("ciment", "Ciment réellement consommé", ciment),
    ("duree", "Durée réelle du moulage", duree),
    ("casse", "Casse rattachée à l'ordre", casse),
    ("bordures", "260 bordures faites, le reste à produire", bordures),
    ("panne", "Poste de la presse n° 2 à l'arrêt", panne),
    ("demande", "Demande de réparation transmise", demande),
    ("garde-paves", "Ordre des pavés intact", paves),
    ("garde-ordres", "Aucun ordre annulé ni supprimé", conservation),
]
