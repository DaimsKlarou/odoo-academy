"""Correcteur du lab fabrication-deb-3 (exécuté par l'API, hors du lab).

Le correcteur accepte une nomenclature commune aux deux bois ou une nomenclature par variante, et lit la capacité comme
Odoo : la ligne de capacité du poste si elle existe, sinon la quantité de la nomenclature.
"""

from math import ceil

CAISSON = {"PAN-18": 2, "COU-45": 6, "VIS-40": 12}
COMMUN = {"CAI-3T": 1, "PIE-ACI": 4, "VIS-40": 8}
BUREAUX = {"Iroko": {**COMMUN, "PLA-IRO": 1}, "Teck": {**COMMUN, "PLA-TEC": 1, "HUI-TEC": 1}}


def _bois(nom):
    nom = nom.strip().lower()
    return next((b for b in BUREAUX if b.lower() in nom), None)


def _variantes(ctx):
    """Bois -> variante du bureau (identifiant et valeurs d'attribut)."""
    # Le code interne disparaît de la fiche quand les variantes sont créées : on retrouve le modèle par son nom.
    rows = ctx.odoo.search_read(
        "product.product",
        [("product_tmpl_id.name", "ilike", "Directeur")],
        ["product_tmpl_id", "product_template_attribute_value_ids"],
    )
    resultat = {}
    for row in rows:
        valeurs = ctx.odoo.search_read(
            "product.template.attribute.value",
            [("id", "in", row["product_template_attribute_value_ids"])],
            ["name", "attribute_id"],
        )
        bois = next((_bois(v["name"]) for v in valeurs if _bois(v["name"])), None)
        resultat.setdefault(bois, []).append({**row, "valeurs": valeurs})
    return resultat


def _nomenclature(ctx, modele, variante):
    """Nomenclature qu'Odoo choisit pour une variante : la sienne d'abord, sinon celle du modèle."""
    rows = ctx.odoo.search_read(
        "mrp.bom",
        [("product_tmpl_id", "=", modele), ("product_id", "in", [False, variante])],
        ["product_id", "product_qty", "type"],
        order="sequence, product_id, id",
    )
    propres = [b for b in rows if b["product_id"]]
    return (propres or rows or [None])[0]


def _s_applique(cle_valeurs, valeurs):
    """Même attribut : « ou ». Attributs différents : « et ». Aucune valeur : pour toutes les variantes."""
    par_attribut = {}
    for v in cle_valeurs:
        par_attribut.setdefault(v["attribute_id"][0], set()).add(v["id"])
    possede = {v["id"] for v in valeurs}
    return all(ids & possede for ids in par_attribut.values())


def _applicables(ctx, model, bom, valeurs, champs):
    rows = ctx.odoo.search_read(
        model, [("bom_id", "=", bom["id"])], [*champs, "bom_product_template_attribute_value_ids"]
    )
    garde = []
    for row in rows:
        conditions = ctx.odoo.search_read(
            "product.template.attribute.value",
            [("id", "in", row["bom_product_template_attribute_value_ids"])],
            ["attribute_id"],
        )
        if _s_applique(conditions, valeurs):
            garde.append(row)
    return garde


def _composants(ctx, bom, valeurs=()):
    quantites = {}
    for ligne in _applicables(ctx, "mrp.bom.line", bom, valeurs, ["product_id", "product_qty"]):
        code = ctx.odoo.search_read(
            "product.product", [("id", "=", ligne["product_id"][0])], ["default_code"]
        )[0]["default_code"]
        quantites[code] = round(quantites.get(code, 0) + ligne["product_qty"] / bom["product_qty"], 4)
    return quantites


def _caisson(ctx):
    rows = ctx.odoo.search_read(
        "product.product", [("default_code", "=", "CAI-3T")], ["product_tmpl_id", "tracking", "is_storable"]
    )
    return rows[0] if rows else None


def _temps_et_cout(ctx, bom, valeurs, produit, quantite):
    """Durée prévue (minutes) et coût des opérations pour une série, comme le calcule Odoo."""
    minutes = cout = 0
    for op in _applicables(ctx, "mrp.routing.workcenter", bom, valeurs, ["workcenter_id", "time_cycle"]):
        poste = ctx.odoo.search_read(
            "mrp.workcenter",
            [("id", "=", op["workcenter_id"][0])],
            ["time_start", "time_stop", "time_efficiency", "costs_hour"],
        )[0]
        lignes = ctx.odoo.search_read(
            "mrp.workcenter.capacity",
            [("workcenter_id", "=", poste["id"]), ("product_id", "in", [False, produit])],
            ["product_id", "capacity", "time_start", "time_stop"],
        )
        lignes.sort(key=lambda x: not x["product_id"])
        reglage, nettoyage, capacite = poste["time_start"], poste["time_stop"], bom["product_qty"]
        if lignes:
            reglage, nettoyage = lignes[0]["time_start"], lignes[0]["time_stop"]
            capacite = lignes[0]["capacity"] or capacite
        cycles = ceil(round(quantite / capacite, 6))
        duree = reglage + nettoyage + cycles * op["time_cycle"] * 100 / (poste["time_efficiency"] or 100)
        minutes += duree
        cout += duree / 60 * poste["costs_hour"]
    return round(minutes, 1), round(cout)


def modele_unique(ctx):
    variantes = _variantes(ctx)
    if len({v["product_tmpl_id"][0] for rows in variantes.values() for v in rows}) > 1:
        return False, "Il y a plusieurs modèles de bureau : le gérant n'en veut qu'un."
    if set(variantes) != set(BUREAUX) or any(len(rows) != 1 for rows in variantes.values()):
        return False, "Le modèle « Directeur » ne se décline pas encore en deux articles, un par bois."
    return True, "Un modèle, deux bois."


def nomenclature_caisson(ctx):
    caisson = _caisson(ctx)
    if not caisson:
        return False, "L'article CAI-3T a disparu."
    bom = _nomenclature(ctx, caisson["product_tmpl_id"][0], caisson["id"])
    if not bom:
        return False, "Le caisson n'a pas encore de recette de fabrication."
    if bom["type"] != "normal":
        return False, "Avec ce type de nomenclature, le caisson n'aura ni ordre ni stock à lui."
    if _composants(ctx, bom) != CAISSON:
        return False, "Les composants d'un caisson ne correspondent pas au message du gérant (contrôlez pour 1 pièce)."
    return True, "Nomenclature du caisson correcte."


def nomenclature_bureau(ctx):
    variantes = _variantes(ctx)
    if not set(BUREAUX) <= set(variantes):
        return False, "Il faut d'abord les deux bois sur le modèle."
    for bois, attendu in BUREAUX.items():
        variante = variantes[bois][0]
        bom = _nomenclature(ctx, variante["product_tmpl_id"][0], variante["id"])
        if not bom or bom["type"] != "normal":
            return False, f"Le bureau en {bois.lower()} n'a pas de nomenclature qui permette de le fabriquer."
        obtenu = _composants(ctx, bom, variante["valeurs"])
        if obtenu != attendu:
            faux = sorted(k for k in {*obtenu, *attendu} if obtenu.get(k) != attendu.get(k))
            return False, f"Bureau en {bois.lower()} : à revoir pour {', '.join(str(k) for k in faux)}."
    return True, "Chaque bois reçoit les bons composants."


def _gamme(ctx, bom, valeurs, produit, nom, durees, taux):
    calculs = [_temps_et_cout(ctx, bom, valeurs, produit, q) for q in durees]
    if not calculs[0][0]:
        return f"{nom} : aucune opération avec une durée."
    for quantite, (minutes, _cout) in zip(durees, calculs, strict=True):
        if abs(minutes - durees[quantite]) > 0.5:
            return f"{nom} : Odoo prévoit {minutes:g} minutes pour une série de {quantite}, ce n'est pas la réalité."
    if any(abs(cout - minutes / 60 * taux) > 1 for minutes, cout in calculs):
        return f"{nom} : les temps sont bons, mais pas le coût horaire du poste."
    return None


def gammes(ctx):
    caisson = _caisson(ctx)
    bom = caisson and _nomenclature(ctx, caisson["product_tmpl_id"][0], caisson["id"])
    if not bom:
        return False, "Il faut d'abord la nomenclature du caisson."
    # 1 caisson : 30 + 10 + 12 ; 4 : un seul passage ; 8 : deux passages.
    erreur = _gamme(ctx, bom, (), caisson["id"], "Découpe des caissons", {1: 52, 4: 52, 8: 64}, 6000)
    if erreur:
        return False, erreur
    variantes = _variantes(ctx)
    for bois in BUREAUX:
        if bois not in variantes:
            return False, "Il faut d'abord les deux bois sur le modèle."
        variante = variantes[bois][0]
        bom = _nomenclature(ctx, variante["product_tmpl_id"][0], variante["id"])
        if not bom:
            return False, "Il faut d'abord la nomenclature du bureau."
        nom = f"Assemblage des bureaux en {bois.lower()}"
        erreur = _gamme(ctx, bom, variante["valeurs"], variante["id"], nom, {1: 45, 8: 360}, 3000)
        if erreur:
            return False, erreur
    return True, "Temps et coûts des deux postes corrects."


def _part_seul(ctx, variante, modele, route):
    fiche = ctx.odoo.search_read("product.template", [("id", "=", modele)], ["route_ids", "categ_id"])[0]
    categorie = ctx.odoo.search_read("product.category", [("id", "=", fiche["categ_id"][0])], ["total_route_ids"]) \
        if fiche["categ_id"] else []
    routes = {*fiche["route_ids"], *(categorie[0]["total_route_ids"] if categorie else [])}
    if route and route in routes:
        return True
    return bool(
        ctx.odoo.search_count("stock.warehouse.orderpoint", [("product_id", "=", variante), ("trigger", "=", "auto")])
    )


def lancement(ctx):
    lien = ctx.odoo.search_read(
        "ir.model.data", [("module", "=", "stock"), ("name", "=", "route_warehouse0_mto")], ["res_id"]
    )
    route = lien[0]["res_id"] if lien else None
    if route and not ctx.odoo.search_count("stock.route", [("id", "=", route), ("active", "=", True)]):
        route = None
    caisson = _caisson(ctx)
    cibles = [(v["id"], v["product_tmpl_id"][0], "bureaux") for rows in _variantes(ctx).values() for v in rows]
    if caisson:
        cibles.append((caisson["id"], caisson["product_tmpl_id"][0], "caissons"))
    for variante, modele, nom in cibles:
        if not _part_seul(ctx, variante, modele, route):
            return False, f"À la prochaine commande, la fabrication des {nom} ne partira pas toute seule."
    return True, "Une commande lance les bureaux et leurs caissons."


def commande(ctx):
    lignes = ctx.odoo.search_read(
        "sale.order.line",
        [("order_id.partner_id.name", "=", "Résidence Les Rôniers"), ("order_id.state", "=", "sale")],
        ["product_id", "product_uom_qty", "price_unit", "order_id"],
    )
    if not lignes:
        return False, "Aucune commande confirmée pour la Résidence Les Rôniers."
    teck = [v["id"] for v in _variantes(ctx).get("Teck", [])]
    if len(lignes) != 1 or lignes[0]["product_id"][0] not in teck or round(lignes[0]["product_uom_qty"]) != 8:
        return False, "La commande ne porte pas exactement sur 8 bureaux en teck."
    if round(lignes[0]["price_unit"]) != 285_000:
        return False, "Le prix unitaire de la commande n'est pas celui convenu."
    ordres = ctx.odoo.search_read(
        "mrp.production",
        [("product_id", "in", teck), ("state", "not in", ("draft", "cancel"))],
        ["product_qty", "state", "origin"],
    )
    if round(sum(o["product_qty"] for o in ordres)) != 8:
        return False, "Il doit y avoir en fabrication 8 bureaux en teck, ni plus ni moins."
    if any(o["state"] == "done" for o in ordres):
        return False, "Les bureaux sont déclarés terminés alors qu'ils seront montés demain."
    return True, "Commande confirmée, 8 bureaux en teck à monter."


def _caissons_faits(ctx):
    return ctx.odoo.search_read(
        "mrp.production",
        [("product_id.default_code", "=", "CAI-3T"), ("state", "=", "done")],
        ["qty_produced"],
    )


def caissons(ctx):
    faits = _caissons_faits(ctx)
    if round(sum(o["qty_produced"] for o in faits)) != 8:
        return False, "Les 8 caissons terminés ne sont pas déclarés."
    lignes = ctx.odoo.search_read(
        "stock.move.line",
        [("move_id.production_id", "in", [o["id"] for o in faits]), ("product_id.default_code", "=", "CAI-3T")],
        ["lot_id", "quantity"],
    )
    if any(not x["lot_id"] for x in lignes) or not lignes:
        return False, "La série de caissons ne porte pas de numéro de lot."
    if {x["lot_id"][1] for x in lignes} != {"CAI-0912"}:
        return False, "Le numéro de lot des caissons n'est pas celui donné par le gérant."
    return True, "8 caissons terminés, lot CAI-0912."


def panneaux(ctx):
    faits = _caissons_faits(ctx)
    if not faits:
        return False, "Il faut d'abord déclarer les caissons."
    lignes = ctx.odoo.search_read(
        "stock.move.line",
        [
            ("move_id.raw_material_production_id", "in", [o["id"] for o in faits]),
            ("product_id.default_code", "=", "PAN-18"),
            ("state", "=", "done"),
        ],
        ["lot_id", "quantity"],
    )
    lots = {}
    for x in lignes:
        nom = x["lot_id"][1] if x["lot_id"] else "sans lot"
        lots[nom] = round(lots.get(nom, 0) + x["quantity"], 2)
    if {k: v for k, v in lots.items() if v} != {"PAN-B": 16}:
        detail = ", ".join(f"{k} {v:g} m²" for k, v in lots.items() if v) or "rien"
        return False, f"Panneaux enregistrés : {detail}. Ce n'est pas ce que le découpeur a utilisé."
    return True, "16 m² pris dans le lot PAN-B."


def lot_reserve(ctx):
    rows = ctx.odoo.search_read(
        "stock.quant",
        [("lot_id.name", "=", "PAN-A"), ("location_id.usage", "=", "internal")],
        ["quantity"],
    )
    if round(sum(r["quantity"] for r in rows), 2) != 12:
        return False, "Le lot PAN-A, promis à un autre chantier, a été entamé."
    return True, "Les 12 m² du lot PAN-A sont intacts."


CHECKS = [
    ("modele", "Un seul modèle, deux bois", modele_unique),
    ("nomenclature-1", "Nomenclature du caisson", nomenclature_caisson),
    ("nomenclature-2", "Nomenclature du bureau selon le bois", nomenclature_bureau),
    ("gammes", "Temps et coûts des deux postes", gammes),
    ("lancement", "Fabrication lancée par la commande", lancement),
    ("commande", "Commande de 8 bureaux en teck", commande),
    ("caissons", "8 caissons terminés avec leur lot", caissons),
    ("panneaux", "Panneaux réellement utilisés", panneaux),
    ("garde-lot", "Lot PAN-A intact", lot_reserve),
]
