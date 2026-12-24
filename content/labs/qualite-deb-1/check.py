"""Correcteur du lab qualite-deb-1 (exécuté par l'API, hors du lab).

Quatre points à créer (préformes, bouchons, volume, livraison), un ordre de 500 bouteilles mesuré à 1,51 L, et
l'arrivage AR-0412 de 8 000 étiquettes à refuser. Le point des étiquettes existait avant : il n'est jamais compté.
"""

PREFORME, BOUCHON, ETIQUETTE, BOUTEILLE = "PREF-28", "BOU-28", "ETI-15", "EAU-15"
CHAMPS = [
    "title",
    "product_ids",
    "product_category_ids",
    "measure_on",
    "test_type",
    "measure_frequency_type",
    "measure_frequency_unit",
    "measure_frequency_unit_value",
    "tolerance_min",
    "tolerance_max",
    "norm",
    "failure_location_ids",
]


def _article(ctx, code):
    rows = ctx.odoo.search_read("product.product", [("default_code", "=", code)], ["id"])
    return rows[0]["id"] if rows else 0


def _points(ctx, operation):
    """Points de contrôle actifs d'un type d'opération : incoming, outgoing ou mrp_operation."""
    return ctx.odoo.search_read("quality.point", [("picking_type_ids.code", "=", operation)], CHAMPS)


def _vise(ctx, point):
    """Articles visés par un point ; ensemble vide = tous les articles."""
    vises = set(point["product_ids"])
    if point["product_category_ids"]:
        rows = ctx.odoo.search_read(
            "product.product", [("categ_id", "child_of", point["product_category_ids"])], ["id"]
        )
        vises |= {r["id"] for r in rows}
    return vises


def _point_article(ctx, operation, code, nom):
    """Le point qui vise cet article et lui seul, ou un message d'aide."""
    article = _article(ctx, code)
    points = _points(ctx, operation)
    for point in points:
        if _vise(ctx, point) == {article}:
            return point, ""
    if any(article in _vise(ctx, p) for p in points):
        return None, f"Un point vise {nom}, mais aussi d'autres articles : il ne doit concerner que cet article."
    return None, f"Aucun point de contrôle ne vise précisément {nom} sur ce type d'opération."


def preformes(ctx):
    point, aide = _point_article(ctx, "incoming", PREFORME, "les préformes")
    if not point:
        return False, aide
    if point["test_type"] != "passfail":
        return False, "Le contrôle des préformes répond par réussite ou échec : le type de test ne convient pas."
    if point["measure_frequency_type"] != "all":
        return False, "Les préformes se contrôlent à chaque arrivage : revoyez la fréquence."
    lieux = ctx.odoo.search_read("stock.location", [("id", "in", point["failure_location_ids"])], ["name"])
    if [x["name"] for x in lieux] != ["Quarantaine"]:
        return False, "En cas d'échec, rien n'envoie les préformes en Quarantaine."
    return True, "Préformes contrôlées à chaque arrivage, Quarantaine prévue en cas d'échec."


def bouchons(ctx):
    point, aide = _point_article(ctx, "incoming", BOUCHON, "les bouchons")
    if not point:
        return False, aide
    if point["test_type"] != "passfail":
        return False, "Le contrôle des bouchons répond par réussite ou échec : le type de test ne convient pas."
    if point["measure_frequency_type"] != "periodical":
        return False, "Le contrôle des bouchons ne suit pas un rythme fixe dans le temps."
    rythme = (point["measure_frequency_unit_value"], point["measure_frequency_unit"])
    if rythme not in ((1, "week"), (7, "day")):
        return False, "Le rythme du contrôle des bouchons n'est pas d'une fois par semaine."
    return True, "Bouchons contrôlés une fois par semaine."


def volume(ctx):
    point, aide = _point_article(ctx, "mrp_operation", BOUTEILLE, "la bouteille de 1,5 L")
    if not point:
        return False, aide
    if point["test_type"] != "measure":
        return False, "Le volume doit être un chiffre relevé, pas un simple oui ou non."
    if point["measure_frequency_type"] != "all":
        return False, "Le volume se mesure à chaque ordre de fabrication."
    limites = (round(point["tolerance_min"], 2), round(point["tolerance_max"], 2))
    if limites != (1.48, 1.52):
        return False, f"Les tolérances vont de {limites[0]} à {limites[1]} : relisez les limites données."
    if round(point["norm"], 2) != 1.5:
        return False, "Les limites sont bonnes, mais la norme n'est pas 1,50."
    return True, "Volume mesuré à chaque ordre, entre 1,48 L et 1,52 L."


def livraison(ctx):
    points = _points(ctx, "outgoing")
    if not points:
        return False, "Aucun point de contrôle sur les livraisons."
    globaux = [p for p in points if not p["product_ids"] and not p["product_category_ids"]]
    if not globaux:
        return False, "Le contrôle des livraisons est limité à certains articles : il doit valoir pour toutes."
    if not any(p["measure_on"] == "operation" for p in globaux):
        return False, "Trois articles livrés demanderaient trois contrôles : il en faut un seul par livraison."
    if not any(p["measure_on"] == "operation" and p["measure_frequency_type"] == "all" for p in globaux):
        return False, "Toutes les livraisons doivent être contrôlées : revoyez la fréquence."
    return True, "Un contrôle unique pour chaque livraison."


def fabrication(ctx):
    ordres = ctx.odoo.search_read(
        "mrp.production", [("product_id.default_code", "=", BOUTEILLE), ("state", "=", "done")], ["qty_produced"]
    )
    bons = [o["id"] for o in ordres if round(o["qty_produced"]) == 500]
    if not bons:
        return False, "Aucun ordre de fabrication de 500 bouteilles n'est terminé."
    mesures = ctx.odoo.search_read(
        "quality.check", [("production_id", "in", bons), ("test_type", "=", "measure")], ["measure", "quality_state"]
    )
    if not mesures:
        return False, "L'ordre est terminé sans mesure : un point ne s'applique pas aux ordres déjà confirmés."
    if not any(round(m["measure"], 2) == 1.51 and m["quality_state"] == "pass" for m in mesures):
        return False, "Le contrôle de volume de cet ordre n'indique pas une réussite à 1,51 L."
    return True, "500 bouteilles terminées, volume de 1,51 L accepté."


def _controle_arrivage(ctx):
    return ctx.odoo.search_read(
        "quality.check",
        [("picking_id.origin", "=", "AR-0412"), ("product_id.default_code", "=", ETIQUETTE)],
        ["quality_state"],
    )


def arrivage(ctx):
    controles = _controle_arrivage(ctx)
    if not any(c["quality_state"] == "fail" for c in controles):
        return False, "Le contrôle des étiquettes de l'arrivage AR-0412 n'est pas en échec."
    mouvements = ctx.odoo.search_read(
        "stock.move.line",
        [("picking_id.origin", "=", "AR-0412"), ("state", "=", "done")],
        ["quantity", "location_dest_id"],
    )
    if round(sum(m["quantity"] for m in mouvements)) != 8000:
        return False, "La réception AR-0412 n'est pas terminée pour les 8 000 étiquettes."
    isolees = ctx.odoo.search_read(
        "stock.quant",
        [("product_id.default_code", "=", ETIQUETTE), ("location_id.name", "=", "Quarantaine")],
        ["quantity"],
    )
    if round(sum(q["quantity"] for q in isolees)) != 8000:
        return False, "Les 8 000 étiquettes refusées ne sont pas en Quarantaine."
    return True, "Arrivage refusé, 8 000 étiquettes isolées."


def alerte(ctx):
    rows = ctx.odoo.search_read(
        "quality.alert",
        [("product_tmpl_id.default_code", "=", ETIQUETTE)],
        ["check_id", "user_id", "reason_id", "action_corrective", "stage_id"],
    )
    if not rows:
        return False, "Aucune alerte qualité ne concerne les étiquettes."
    controles = {c["id"] for c in _controle_arrivage(ctx)}
    liees = [r for r in rows if r["check_id"] and r["check_id"][0] in controles]
    if not liees:
        return False, "L'alerte n'est pas rattachée au contrôle en échec : créez-la depuis ce contrôle."
    a = liees[0]
    if not a["user_id"] or a["user_id"][1] != "Yao Brindou":
        return False, "L'alerte n'est pas confiée à M. Yao Brindou."
    raison = ctx.odoo.search_read(
        "quality.reason", [("id", "=", a["reason_id"][0] if a["reason_id"] else 0)], ["name"]
    )
    if not raison or raison[0]["name"] not in ("Parts Quality", "Qualité des composants"):
        return False, "La cause première de l'alerte n'est pas celle du ticket."
    texte = str(a["action_corrective"] or "").lower()
    if "imprim" not in texte or not ("5" in texte or "cinq" in texte):
        return False, "L'action corrective doit dire ce qui est convenu avec le fournisseur, et sous quel délai."
    return True, "Alerte reliée au contrôle, confiée et documentée."


def alerte_ouverte(ctx):
    fermees = ctx.odoo.search_count(
        "quality.alert", [("product_tmpl_id.default_code", "=", ETIQUETTE), ("stage_id.done", "=", True)]
    )
    if fermees:
        return False, "L'alerte des étiquettes est clôturée alors que le fournisseur n'a pas encore livré."
    return True, "Aucune alerte d'étiquette clôturée trop tôt."


def point_etiquette(ctx):
    article = _article(ctx, ETIQUETTE)
    if not any(_vise(ctx, p) == {article} for p in _points(ctx, "incoming")):
        return False, "Le point de contrôle des étiquettes, qui existait déjà, a disparu ou a changé d'articles."
    return True, "Le contrôle existant des étiquettes est conservé."


def stock_sain(ctx):
    rows = ctx.odoo.search_read(
        "stock.quant",
        [("product_id.default_code", "=", ETIQUETTE), ("location_id.usage", "=", "internal")],
        ["quantity", "location_id"],
    )
    sain = round(sum(r["quantity"] for r in rows if "Quarantaine" not in r["location_id"][1]))
    if sain > 2500:
        return False, "Des étiquettes refusées sont entrées dans le stock normal : l'atelier peut les utiliser."
    return True, "Aucune étiquette refusée dans le stock normal."


CHECKS = [
    ("preformes", "Préformes contrôlées à chaque arrivage", preformes),
    ("bouchons", "Bouchons contrôlés chaque semaine", bouchons),
    ("volume", "Volume mesuré à chaque ordre", volume),
    ("livraison", "Un contrôle par livraison", livraison),
    ("fabrication", "500 bouteilles mesurées à 1,51 L", fabrication),
    ("arrivage", "Arrivage AR-0412 refusé et isolé", arrivage),
    ("alerte", "Alerte complète pour les étiquettes", alerte),
    ("garde-alerte", "Alerte laissée ouverte", alerte_ouverte),
    ("garde-point", "Contrôle des étiquettes conservé", point_etiquette),
    ("garde-stock", "Stock normal sans étiquette refusée", stock_sain),
]
