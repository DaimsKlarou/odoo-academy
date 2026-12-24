"""Correcteur du lab logistique-deb-2 (exécuté par l'API, hors du lab).

Codes-barres (dont le carton de 48), scan obligatoire à la livraison, colis CTN et palette PAL, deux modes de
livraison, et un devis de 60 kg par car : 1 000 + 60 x 150 = 10 000 FCFA.
"""

CODES = {"Cahier 200 pages": "6180001000019", "Ramette A4": "6180001000026", "Stylo bleu": "6180001000033"}
CODE_CARTON = "6180001000040"
ANCIEN = "Cahier grand format (ancien modèle)"
LYCEE, COLLEGE = "Lycée du Canal", "Collège Moderne de Daloa"
TARIF_CAR = {5: 3_000, 20: 3_000, 21: 4_150, 60: 10_000, 100: 16_000}


def _nombre(valeur):
    return f"{valeur:,.0f}".replace(",", " ")


def codes_articles(ctx):
    faux = []
    for nom, code in CODES.items():
        rows = ctx.odoo.search_read("product.product", [("name", "=", nom)], ["barcode"])
        if not rows or rows[0]["barcode"] != code:
            faux.append(nom)
    if faux:
        return False, "Le code-barres n'est pas celui de l'emballage pour : " + ", ".join(faux) + "."
    return True, "Les trois articles portent le code de leur emballage."


def code_carton(ctx):
    rows = ctx.odoo.search_read("product.uom", [("barcode", "=", CODE_CARTON)], ["uom_id", "product_id"])
    if not rows:
        return False, "Aucun conditionnement ne porte le code du carton de 48 cahiers."
    [article] = ctx.odoo.search_read("product.product", [("id", "=", rows[0]["product_id"][0])], ["name", "uom_id"])
    if article["name"] != "Cahier 200 pages":
        return False, "Le code du carton est rattaché à un autre article que le cahier 200 pages."
    facteurs = {
        u["id"]: u["factor"]
        for u in ctx.odoo.search_read(
            "uom.uom", [("id", "in", [rows[0]["uom_id"][0], article["uom_id"][0]])], ["factor"]
        )
    }
    contenu = facteurs[rows[0]["uom_id"][0]] / facteurs[article["uom_id"][0]]
    if round(contenu, 3) != 48:
        return False, f"Un scan du carton compterait pour {contenu:g} cahier(s)."
    return True, "Un scan du carton compte pour 48 cahiers."


def scan_obligatoire(ctx):
    rows = ctx.odoo.search_read(
        "stock.picking.type",
        [("code", "=", "outgoing")],
        ["restrict_scan_product", "barcode_allow_extra_product"],
    )
    if not rows or not all(r["restrict_scan_product"] for r in rows):
        return False, "Une livraison peut encore être validée sans que les produits soient scannés."
    if any(r["barcode_allow_extra_product"] for r in rows):
        return False, "Un article non commandé peut encore être ajouté à une livraison."
    return True, "Scan du produit obligatoire, articles supplémentaires refusés."


def _type(ctx, prefixe):
    """Types de colis dont la numérotation commence par ce préfixe."""
    rows = ctx.odoo.search_read(
        "stock.package.type", [("sequence_id", "!=", False)], ["name", "sequence_id", "base_weight"]
    )
    sequences = {
        s["id"]: (s["prefix"] or "").upper()
        for s in ctx.odoo.search_read("ir.sequence", [("id", "in", [r["sequence_id"][0] for r in rows])], ["prefix"])
    }
    return [r for r in rows if sequences.get(r["sequence_id"][0], "").startswith(prefixe)]


def types_colis(ctx):
    for prefixe, nom, poids in (("CTN", "carton", 0.5), ("PAL", "palette", 15)):
        types = _type(ctx, prefixe)
        if not types:
            return False, f"Aucun type de colis ne numérote les emballages en {prefixe}."
        if not any(abs(t["base_weight"] - poids) < 0.001 for t in types):
            return False, f"Le poids à vide du type « {nom} » ne correspond pas à la demande."
    return True, "Cartons en CTN et palettes en PAL, avec leur poids à vide."


def expedition(ctx):
    lignes = ctx.odoo.search_read(
        "stock.move.line",
        [("picking_id.partner_id.name", "=", LYCEE), ("state", "=", "done")],
        ["product_id", "quantity", "result_package_id"],
    )
    if not lignes:
        return False, "La commande du Lycée du Canal n'est pas encore expédiée."
    totaux, contenu = {}, {}
    for ligne in lignes:
        article = ligne["product_id"][1].split("]")[-1].strip()
        totaux[article] = totaux.get(article, 0) + ligne["quantity"]
        if not ligne["result_package_id"]:
            return False, f"L'article « {article} » est parti sans carton."
        contenu.setdefault(ligne["result_package_id"][0], set()).add(article)
    if {k: round(v) for k, v in totaux.items()} != {"Cahier 200 pages": 48, "Ramette A4": 10, "Stylo bleu": 100}:
        return False, "Les quantités expédiées ne sont pas celles de la commande du lycée."
    if sorted(map(sorted, contenu.values())) != [["Cahier 200 pages"], ["Ramette A4", "Stylo bleu"]]:
        return False, "La répartition dans les cartons n'est pas celle qui est demandée."
    cartons = ctx.odoo.search_read(
        "stock.package", [("id", "in", list(contenu))], ["package_type_id", "parent_package_id"]
    )
    types_ctn, types_pal = ({t["id"] for t in _type(ctx, p)} for p in ("CTN", "PAL"))
    if any(not c["package_type_id"] or c["package_type_id"][0] not in types_ctn for c in cartons):
        return False, "Les deux premiers colis ne sont pas du type « carton »."
    palettes = {c["parent_package_id"][0] if c["parent_package_id"] else False for c in cartons}
    if len(palettes) != 1 or False in palettes:
        return False, "Les deux cartons sont partis, mais pas ensemble sur une palette."
    [palette] = ctx.odoo.search_read("stock.package", [("id", "in", list(palettes))], ["package_type_id"])
    if not palette["package_type_id"] or palette["package_type_id"][0] not in types_pal:
        return False, "Le colis qui contient les deux cartons n'est pas du type « palette »."
    return True, "Deux cartons sur une palette, commande complète expédiée."


def _prix_regles(regles, poids):
    """Même lecture qu'Odoo : la première règle qui convient, dans l'ordre. None si aucune ne convient."""
    for r in regles:
        if r["variable"] != "weight":
            return None
        ecart = poids - r["max_value"]
        tests = {"==": ecart == 0, "<=": ecart <= 0, "<": ecart < 0, ">=": ecart >= 0, ">": ecart > 0}
        if tests[r["operator"]]:
            return r["list_base_price"] + r["list_price"] * (poids if r["variable_factor"] == "weight" else 1)
    return None


def _regles(ctx, transporteur):
    return ctx.odoo.search_read(
        "delivery.price.rule",
        [("carrier_id", "=", transporteur)],
        ["variable", "operator", "max_value", "list_base_price", "list_price", "variable_factor"],
        order="sequence, list_price, id",
    )


def _car(ctx):
    """(transporteur au bon tarif ou None, premier défaut constaté)."""
    defaut = "Aucun mode de livraison ne calcule son prix d'après des règles."
    for c in ctx.odoo.search_read(
        "delivery.carrier", [("delivery_type", "=", "base_on_rule")], ["name", "margin", "fixed_margin", "max_weight"]
    ):
        regles = _regles(ctx, c["id"])
        ecart = None
        for poids, attendu in TARIF_CAR.items():
            prix = _prix_regles(regles, poids)
            prix = None if prix is None else prix * (1 + c["margin"]) + c["fixed_margin"]
            if prix is None or round(prix) != attendu:
                obtenu = "aucun prix" if prix is None else f"{_nombre(prix)} FCFA"
                ecart = f"Pour {poids} kg par car, Odoo donnerait {obtenu} : relisez la grille du transporteur."
                break
        if ecart is None and _prix_regles(regles, 101) is not None and not 0 < c["max_weight"] <= 100:
            ecart = "Un envoi de plus de 100 kg serait accepté, alors que le car le refuse."
        if ecart is None:
            return c["id"], ""
        defaut = ecart
    return None, defaut


def tarif_car(ctx):
    car, defaut = _car(ctx)
    if car is None:
        return False, defaut
    return True, "La grille du car est respectée à chaque tranche."


def coursier(ctx):
    rows = ctx.odoo.search_read(
        "delivery.carrier",
        [("delivery_type", "=", "fixed")],
        ["name", "fixed_price", "free_over", "amount", "tracking_url"],
    )
    candidats = [r for r in rows if round(r["fixed_price"]) == 2_500]
    if not candidats:
        return False, "Aucun mode de livraison à prix fixe de 2 500 FCFA pour le coursier."
    if not any(r["free_over"] and round(r["amount"]) == 200_000 for r in candidats):
        return False, "La course n'est pas offerte à partir du montant de commande annoncé."
    if not any("suivi.example/colis/<shipmenttrackingnumber>" in (r["tracking_url"] or "") for r in candidats):
        return False, "Le lien de suivi du coursier ne mène pas à la page de chaque envoi."
    return True, "Coursier à 2 500 FCFA, offert dès 200 000 FCFA, avec son lien de suivi."


def devis_college(ctx):
    rows = ctx.odoo.search_read("sale.order", [("partner_id.name", "=", COLLEGE)], ["state", "carrier_id"])
    if not rows:
        return False, "Le devis du Collège Moderne de Daloa a disparu."
    lignes = ctx.odoo.search_read(
        "sale.order.line",
        [("order_id.partner_id.name", "=", COLLEGE), ("is_delivery", "=", True)],
        ["price_unit", "product_uom_qty"],
    )
    port = round(sum(x["price_unit"] * x["product_uom_qty"] for x in lignes))
    if not lignes:
        return False, "Le devis du collège n'a pas de ligne de port."
    if port != 10_000:
        return False, f"Le port du collège est de {_nombre(port)} FCFA : recalculez-le avec le poids de la commande."
    if any(r["state"] != "sale" for r in rows):
        return False, "Le port est juste, mais le devis du collège n'est pas confirmé."
    return True, "Port de 10 000 FCFA ajouté, commande confirmée."


def ancien_conserve(ctx):
    rows = ctx.odoo.search_count("product.product", [("name", "=", ANCIEN), ("active", "in", [True, False])])
    if rows != 1:
        return False, "L'ancien cahier a été supprimé ou renommé : sa fiche devait rester dans l'historique."
    return True, "La fiche de l'ancien cahier est conservée."


def stock_garde(ctx):
    corrections = ctx.odoo.search_count("stock.move", [("is_inventory", "=", True), ("state", "=", "done")])
    if corrections:
        return False, "Une correction de stock a été enregistrée, alors que personne ne l'a demandée."
    return True, "Aucune correction de stock."


CHECKS = [
    ("codes", "Codes-barres des trois articles", codes_articles),
    ("carton", "Code du carton de 48 cahiers", code_carton),
    ("scan", "Scan obligatoire sur les livraisons", scan_obligatoire),
    ("types", "Types de colis CTN et PAL", types_colis),
    ("palette", "Commande du lycée expédiée sur palette", expedition),
    ("car", "Tarif du car", tarif_car),
    ("coursier", "Coursier en ville", coursier),
    ("devis", "Port et confirmation du collège", devis_college),
    ("garde-ancien", "Fiche de l'ancien cahier conservée", ancien_conserve),
    ("garde-stock", "Aucune correction de stock", stock_garde),
]
