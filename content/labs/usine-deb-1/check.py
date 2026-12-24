"""Correcteur du lab usine-deb-1 (exécuté par l'API, hors du lab).

Coût attendu du lot : 2 000 kg × 1 800 + 9 h × 40 000 = 3 960 000 FCFA, dont 81 % pour 740 kg de beurre.
"""

SEMAINE = [(str(jour), 6.0, 22.0) for jour in range(5)] + [("5", 6.0, 12.0)]
BUREAUX = [(str(jour), debut, fin) for jour in range(5) for debut, fin in ((8.0, 12.0), (13.0, 17.0))]


def _horaires(ctx, calendrier):
    """Plages ouvertes d'un calendrier, sans les pauses, les plages qui se suivent étant réunies."""
    lignes = ctx.odoo.search_read(
        "resource.calendar.attendance",
        [("calendar_id", "=", calendrier), ("day_period", "!=", "lunch"), ("display_type", "=", False)],
        ["dayofweek", "hour_from", "hour_to"],
    )
    plages = []
    for jour, debut, fin in sorted((x["dayofweek"], x["hour_from"], x["hour_to"]) for x in lignes):
        if plages and plages[-1][0] == jour and abs(plages[-1][2] - debut) < 0.01:
            plages[-1] = (jour, plages[-1][1], fin)
        else:
            plages.append((jour, debut, fin))
    return plages


def _codes(ctx, lignes):
    """Code article de chaque ligne (dans l'ordre)."""
    produits = ctx.odoo.search_read(
        "product.product", [("id", "in", [x["product_id"][0] for x in lignes])], ["default_code"]
    )
    codes = {p["id"]: p["default_code"] for p in produits}
    return [codes[x["product_id"][0]] for x in lignes]


def sous_produits(ctx):
    boms = ctx.odoo.search_read(
        "mrp.bom", [("product_tmpl_id.default_code", "=", "BEURRE"), ("type", "=", "normal")], ["product_qty"]
    )
    message = "La nomenclature du beurre ne contient pas de sous-produits."
    for bom in boms:
        lignes = ctx.odoo.search_read(
            "mrp.bom.byproduct", [("bom_id", "=", bom["id"])], ["product_id", "product_qty", "cost_share"]
        )
        composants = ctx.odoo.search_read(
            "mrp.bom.line", [("bom_id", "=", bom["id"])], ["product_id", "product_qty"]
        )
        if not lignes:
            continue
        # Quantités ramenées à 1 000 kg de fèves : toute taille de lot est acceptée.
        feves = sum(x["product_qty"] for x, c in zip(composants, _codes(ctx, composants)) if c == "FEVE")
        if not feves or abs(bom["product_qty"] * 1000 / feves - 370) > 0.5:
            message = "La recette du beurre a changé : 1 000 kg de fèves doivent toujours donner 370 kg de beurre."
            continue
        codes = _codes(ctx, lignes)
        quantites = {c: round(x["product_qty"] * 1000 / feves) for x, c in zip(lignes, codes)}
        if quantites != {"TOURTEAU": 430, "COQUE": 120}:
            message = "Les sous-produits ou leurs quantités ne correspondent pas au ticket."
            continue
        if {c: round(x["cost_share"], 2) for x, c in zip(lignes, codes)} != {"TOURTEAU": 18, "COQUE": 1}:
            message = "Les quantités sont bonnes, mais pas les parts de coût (colonne masquée par défaut)."
            continue
        return True, "Tourteau et coques sortent de la nomenclature avec 18 % et 1 % du coût."
    return False, message


def calendrier(ctx):
    [presse] = ctx.odoo.search_read("mrp.workcenter", [("code", "=", "PRESSE")], ["resource_calendar_id"])
    if not presse["resource_calendar_id"]:
        return False, "La presse n'a plus de calendrier."
    plages = _horaires(ctx, presse["resource_calendar_id"][0])
    if plages != SEMAINE:
        heures = sum(fin - debut for _, debut, fin in plages)
        return False, f"La presse est ouverte {heures:g} h par semaine : relisez les plages, jour par jour."
    return True, "La presse est ouverte 86 h par semaine, samedi matin compris."


def lot(ctx):
    ordres = ctx.odoo.search_read(
        "mrp.production", [("product_id.default_code", "=", "BEURRE"), ("state", "=", "done")], ["qty_produced"]
    )
    if not ordres:
        return False, "Aucun ordre de fabrication de beurre n'est terminé."
    if len(ordres) > 1:
        return False, "Un seul lot a été pressé : il ne doit y avoir qu'un ordre terminé."
    ordre = ordres[0]["id"]
    if round(ordres[0]["qty_produced"]) != 740:
        return False, "La quantité de beurre produite n'est pas celle qui a été pesée."
    feves = ctx.odoo.search_read(
        "stock.move", [("raw_material_production_id", "=", ordre), ("state", "=", "done")], ["quantity"]
    )
    if round(sum(x["quantity"] for x in feves)) != 2000:
        return False, "La quantité de fèves consommée n'est pas celle du lot."
    sorties = ctx.odoo.search_read(
        "stock.move",
        [("production_id", "=", ordre), ("state", "=", "done"), ("product_id.default_code", "!=", "BEURRE")],
        ["product_id", "quantity", "cost_share"],
    )
    if not sorties:
        return False, "L'ordre est terminé sans sous-produit : il suivait encore l'ancienne nomenclature."
    codes = _codes(ctx, sorties)
    if {c: round(x["quantity"]) for x, c in zip(sorties, codes)} != {"TOURTEAU": 850, "COQUE": 240}:
        return False, "Les quantités de sous-produits ne sont pas celles qui ont été pesées."
    if {c: round(x["cost_share"], 2) for x, c in zip(sorties, codes)} != {"TOURTEAU": 18, "COQUE": 1}:
        return False, "Sur l'ordre, les parts de coût des sous-produits ne sont pas celles de la direction."
    return True, "Lot terminé : 740 kg de beurre, 850 kg de tourteau et 240 kg de coques."


def temps_presse(ctx):
    travaux = ctx.odoo.search_read(
        "mrp.workorder",
        [("production_id.product_id.default_code", "=", "BEURRE"), ("state", "=", "done")],
        ["duration"],
    )
    minutes = sum(x["duration"] for x in travaux)
    if not travaux:
        return False, "Aucun ordre de travail de pressage n'est terminé."
    if abs(minutes - 540) > 2:
        return False, f"Le temps réel enregistré est de {minutes:g} minutes : ce n'est pas la durée du ticket."
    return True, "9 heures de presse enregistrées, donc 360 000 FCFA dans le coût du lot."


def nomenclature_cartons(ctx):
    boms = ctx.odoo.search_read(
        "mrp.bom",
        [("product_tmpl_id.default_code", "=", "BEURRE-25"), ("type", "=", "subcontract")],
        ["product_qty", "subcontractor_ids"],
    )
    if not boms:
        return False, "Aucune nomenclature de sous-traitance pour le carton de 25 kg."
    [banco] = ctx.odoo.search_read("res.partner", [("name", "=", "Conditionnement du Banco")], ["id"])
    for bom in boms:
        lignes = ctx.odoo.search_read(
            "mrp.bom.line", [("bom_id", "=", bom["id"])], ["product_id", "product_qty"]
        )
        besoins = {c: x["product_qty"] / bom["product_qty"] for x, c in zip(lignes, _codes(ctx, lignes))}
        if banco["id"] in bom["subcontractor_ids"] and besoins == {"BEURRE": 25, "CART-VIDE": 1}:
            return True, "Conditionnement du Banco met 25 kg de beurre dans 1 carton."
    return False, "Vérifiez le sous-traitant et les composants fournis pour un carton plein."


def _commandes(ctx):
    """Lignes de commande confirmées de cartons pleins chez le sous-traitant."""
    return ctx.odoo.search_read(
        "purchase.order.line",
        [
            ("order_id.partner_id.name", "=", "Conditionnement du Banco"),
            ("order_id.state", "in", ["purchase", "done"]),
            ("product_id.default_code", "=", "BEURRE-25"),
        ],
        ["product_qty", "price_unit", "qty_received"],
    )


def commande(ctx):
    lignes = _commandes(ctx)
    if not lignes:
        return False, "Aucune commande de cartons confirmée chez Conditionnement du Banco."
    if round(sum(x["product_qty"] for x in lignes)) != 20:
        return False, "La quantité commandée n'est pas de 20 cartons."
    if any(round(x["price_unit"]) != 1500 for x in lignes):
        return False, "Le prix de la prestation n'est pas celui du ticket."
    if any(x["qty_received"] for x in lignes):
        return False, "Les cartons sont déjà réceptionnés, alors que le sous-traitant n'a pas encore livré."
    return True, "20 cartons commandés à 1 500 FCFA, en attente de livraison."


def envoi(ctx):
    [societe] = ctx.odoo.search_read("res.company", [], ["subcontracting_location_id"], order="id", limit=1)
    lieux = ctx.odoo.search_read(
        "stock.location", [("id", "child_of", societe["subcontracting_location_id"][0])], ["id"]
    )
    chez_lui = [x["id"] for x in lieux]
    mouvements = ctx.odoo.search_read(
        "stock.move",
        [
            ("state", "=", "done"),
            ("location_dest_id", "in", chez_lui),
            ("location_id", "not in", chez_lui),
            ("location_id.usage", "=", "internal"),
            ("product_id.default_code", "in", ["BEURRE", "CART-VIDE"]),
        ],
        ["product_id", "quantity"],
    )
    if not mouvements:
        return False, "Rien n'est encore parti chez le sous-traitant : il attend la marchandise."
    totaux = {}
    for mouvement, code in zip(mouvements, _codes(ctx, mouvements)):
        totaux[code] = totaux.get(code, 0) + round(mouvement["quantity"])
    if totaux != {"BEURRE": 500, "CART-VIDE": 20}:
        return False, "Les quantités envoyées ne permettent pas de faire 20 cartons pleins, ni plus ni moins."
    return True, "500 kg de beurre et 20 cartons vides sont chez le sous-traitant."


def garde_bureaux(ctx):
    [societe] = ctx.odoo.search_read("res.company", [], ["resource_calendar_id"], order="id", limit=1)
    calendrier_societe = societe["resource_calendar_id"]
    if not calendrier_societe or _horaires(ctx, calendrier_societe[0]) != BUREAUX:
        return False, "Les horaires des bureaux ont changé : la presse a besoin de son propre calendrier."
    return True, "Les bureaux gardent leurs 40 heures."


CHECKS = [
    ("sous-produits", "Sous-produits et parts de coût", sous_produits),
    ("calendrier", "Calendrier de la presse", calendrier),
    ("lot", "Lot 1 terminé avec les quantités pesées", lot),
    ("temps", "Temps réel de la presse", temps_presse),
    ("sous-traitance", "Nomenclature de sous-traitance", nomenclature_cartons),
    ("commande", "Commande de 20 cartons", commande),
    ("envoi", "Marchandise envoyée au sous-traitant", envoi),
    ("garde-bureaux", "Horaires des bureaux inchangés", garde_bureaux),
]
