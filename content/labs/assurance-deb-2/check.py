"""Correcteur du lab assurance-deb-2 (exécuté par l'API, hors du lab). Aucun contrôle ne dépend de la date du jour.

Prix attendus : auto 240 000 par an et 126 000 par semestre ; santé 45 000 par mois et 132 000 par trimestre.
"""

import unicodedata

NOMS = {12: "à l'année", 6: "au semestre", 3: "au trimestre", 1: "au mois"}
CLIENT = "Coursiers du Golfe"


def _simple(texte):
    texte = unicodedata.normalize("NFKD", texte or "")
    return " ".join("".join(c for c in texte if not unicodedata.combining(c)).lower().split())


def _fcfa(montant):
    return f"{montant:,.0f} FCFA".replace(",", " ")


def _mois(plan):
    return plan["billing_period_value"] * {"month": 1, "year": 12}.get(plan["billing_period_unit"], 0)


def _plans(ctx):
    """Durée en mois de chaque plan récurrent actif."""
    champs = ["billing_period_value", "billing_period_unit"]
    return {p["id"]: _mois(p) for p in ctx.odoo.search_read("sale.subscription.plan", [], champs)}


def _produit(ctx, nom):
    champs = ["x_name", "x_branche", "x_article_id", "x_conditions"]
    trouves = [p for p in ctx.odoo.search_read("x_produit", [], champs) if _simple(p["x_name"]) == _simple(nom)]
    return trouves[0] if len(trouves) == 1 else None


def plans(ctx):
    durees = set(_plans(ctx).values())
    manque = [NOMS[m] for m in (6, 3) if m not in durees]
    if manque:
        return False, f"Aucun plan récurrent ne facture {' ni '.join(manque)}."
    return True, "Les périodicités au semestre et au trimestre existent."


def _article(ctx, nom, attendus):
    produit = _produit(ctx, nom)
    if not produit:
        return False, f"Le produit d'assurance « {nom} » est introuvable, ou créé en double."
    if not produit["x_article_id"]:
        return False, f"« {nom} » n'a pas d'article facturé."
    [article] = ctx.odoo.search_read(
        "product.product",
        [("id", "=", produit["x_article_id"][0]), ("active", "in", [True, False])],
        ["name", "type", "recurring_invoice", "taxes_id", "product_tmpl_id"],
    )
    if _simple(article["name"]) == _simple("Prime Habitation Sérénité"):
        return False, f"« {nom} » facture l'article de l'habitation : il lui faut le sien."
    if article["type"] != "service":
        return False, f"L'article de « {nom} » n'est pas un service : une prime ne se stocke pas."
    if not article["recurring_invoice"]:
        return False, f"L'article de « {nom} » ne se renouvelle pas : il n'est pas vendu en abonnement."
    if article["taxes_id"]:
        return False, f"L'article de « {nom} » porte une taxe de vente : le ticket demande de n'en mettre aucune."
    durees = _plans(ctx)
    prix = {}
    for regle in ctx.odoo.search_read(
        "product.pricelist.item",
        [("product_tmpl_id", "=", article["product_tmpl_id"][0]), ("plan_id", "!=", False)],
        ["plan_id", "fixed_price", "compute_price", "product_id"],
    ):
        prix.setdefault(durees.get(regle["plan_id"][0]), set()).add(round(regle["fixed_price"]))
    for mois, montant in attendus.items():
        if mois not in prix:
            return False, f"« {nom} » n'a pas de tarif récurrent {NOMS[mois]}."
        if prix[mois] != {montant}:
            lus = " et ".join(_fcfa(p) for p in sorted(prix[mois]))
            return False, f"« {nom} » : le tarif {NOMS[mois]} est de {lus}, ce n'est pas le prix du ticket."
    if set(prix) - set(attendus):
        return False, f"« {nom} » propose une périodicité que la direction n'a pas demandée."
    return True, f"« {nom} » : article récurrent, sans taxe, avec ses deux tarifs."


def article_auto(ctx):
    return _article(ctx, "Auto Liberté", {12: 240_000, 6: 126_000})


def article_sante(ctx):
    return _article(ctx, "Santé Famille", {1: 45_000, 3: 132_000})


def _garanties(ctx, nom, branche, attendues):
    produit = _produit(ctx, nom)
    if not produit:
        return False, f"Le produit d'assurance « {nom} » est introuvable, ou créé en double."
    if produit["x_branche"] != branche:
        return False, f"La branche de « {nom} » n'est pas la bonne."
    champs = {"x_taux": "taux pris en charge", "x_franchise": "franchise", "x_plafond": "plafond",
              "x_carence_jours": "délai de carence"}  # fmt: skip
    lignes = ctx.odoo.search_read("x_garantie", [("x_produit_id", "=", produit["id"])], ["x_name", *champs])
    lues = {_simple(g["x_name"]): g for g in lignes}
    if len(lignes) != len(attendues):
        return False, f"« {nom} » doit avoir {len(attendues)} garanties, vous en avez {len(lignes)}."
    for garantie, valeurs in attendues.items():
        lue = lues.get(_simple(garantie))
        if not lue:
            return False, f"« {nom} » : la garantie « {garantie} » manque ou porte un autre nom."
        for champ, attendu in zip(champs, valeurs, strict=True):
            if round(lue[champ], 2) != attendu:
                return False, f"« {nom} », garantie « {garantie} » : relisez le {champs[champ]}.".replace(
                    "le franchise", "la franchise"
                )
    return True, f"Les {len(attendues)} garanties de « {nom} » sont justes."


def garanties_auto(ctx):
    return _garanties(
        ctx, "Auto Liberté", "auto",
        {
            "Responsabilité civile": (100, 0, 0, 0),
            "Bris de glace": (100, 25_000, 300_000, 0),
            "Vol": (80, 100_000, 6_000_000, 0),
        },
    )  # fmt: skip


def garanties_sante(ctx):
    ok, detail = _garanties(
        ctx, "Santé Famille", "sante",
        {
            "Consultation": (80, 0, 500_000, 30),
            "Optique": (70, 0, 100_000, 90),
            "Hospitalisation": (90, 0, 3_000_000, 0),
        },
    )  # fmt: skip
    if ok and "par assure et par annee" not in _simple(_produit(ctx, "Santé Famille")["x_conditions"]):
        return False, "« Santé Famille » : la phrase sur les plafonds manque dans ses conditions."
    return ok, detail


def _devis(ctx):
    return ctx.odoo.search_read(
        "sale.order",
        [("partner_id.name", "=", CLIENT), ("state", "!=", "cancel")],
        ["state", "plan_id", "amount_total", "order_line"],
    )


def devis(ctx):
    commandes = _devis(ctx)
    if not commandes:
        return False, f"Aucun devis pour {CLIENT}."
    if len(commandes) > 1:
        return False, f"{len(commandes)} devis pour {CLIENT} : annulez ceux qui sont en trop."
    [commande] = commandes
    if commande["state"] not in ("draft", "sent"):
        return False, "Le devis est déjà confirmé : le client n'a pas encore donné son accord."
    if not commande["plan_id"] or _plans(ctx).get(commande["plan_id"][0]) != 6:
        return False, "Le devis n'est pas au plan semestriel."
    produit = _produit(ctx, "Auto Liberté")
    lignes = ctx.odoo.search_read(
        "sale.order.line", [("order_id", "=", commande["id"]), ("display_type", "=", False)], ["product_id"]
    )
    if not produit or not produit["x_article_id"] or [x["product_id"] and x["product_id"][0] for x in lignes] != [
        produit["x_article_id"][0]
    ]:
        return False, "Le devis doit contenir une seule ligne : l'article facturé de « Auto Liberté »."
    if round(commande["amount_total"]) != 126_000:
        return False, f"Le devis s'élève à {_fcfa(commande['amount_total'])} : ce n'est pas la prime d'un semestre."
    return True, "Devis de 126 000 FCFA par semestre, non confirmé."


def police(ctx):
    polices = ctx.odoo.search_read(
        "x_police",
        [("x_name", "=", "POL-AUTO-2001")],
        ["x_produit_id", "x_souscripteur_id", "x_date_effet", "x_date_echeance", "x_etat", "x_capital",
         "x_prime_annuelle", "x_abonnement_id"],
    )  # fmt: skip
    if len(polices) != 1:
        return False, "Il faut une police, et une seule, au numéro POL-AUTO-2001."
    [lue] = polices
    produit = _produit(ctx, "Auto Liberté")
    if not produit or lue["x_produit_id"][0] != produit["id"] or lue["x_souscripteur_id"][1] != CLIENT:
        return False, "Le produit ou le souscripteur de la police n'est pas le bon."
    if lue["x_etat"] != "projet":
        return False, "La police n'est pas au stade de la proposition : le client n'a encore rien signé ni payé."
    if (str(lue["x_date_effet"]), str(lue["x_date_echeance"])) != ("2027-01-01", "2027-12-31"):
        return False, "Les dates de la police ne sont pas celles du ticket."
    if round(lue["x_capital"]) != 8_500_000:
        return False, "La valeur assurée du véhicule manque ou n'est pas la bonne."
    if round(lue["x_prime_annuelle"]) != 252_000:
        return False, "La prime annuelle ne correspond pas à deux semestres."
    if not lue["x_abonnement_id"] or lue["x_abonnement_id"][0] not in [c["id"] for c in _devis(ctx)]:
        return False, f"La police n'est pas reliée au devis de {CLIENT}."
    return True, "Police au stade de la proposition, reliée au devis."


def garde_habitation(ctx):
    produit = _produit(ctx, "Habitation Sérénité")
    if not produit or not produit["x_article_id"]:
        return False, "Le produit « Habitation Sérénité » a été modifié ou supprimé."
    garanties = ctx.odoo.search_read(
        "x_garantie", [("x_produit_id", "=", produit["id"])], ["x_franchise", "x_plafond", "x_taux"]
    )
    if sorted((round(g["x_taux"]), round(g["x_franchise"]), round(g["x_plafond"])) for g in garanties) != [
        (90, 25_000, 2_000_000),
        (100, 50_000, 15_000_000),
    ]:
        return False, "Les garanties de « Habitation Sérénité » ont changé : ce produit est déjà en service."
    durees = _plans(ctx)
    prix = ctx.odoo.search_read(
        "product.pricelist.item",
        [("product_tmpl_id.name", "=", "Prime Habitation Sérénité"), ("plan_id", "!=", False)],
        ["plan_id", "fixed_price"],
    )
    if [(durees.get(p["plan_id"][0]), round(p["fixed_price"])) for p in prix] != [(12, 90_000)]:
        return False, "Le tarif annuel de « Habitation Sérénité » a changé : ce produit est déjà en service."
    return True, "« Habitation Sérénité » n'a pas changé."


CHECKS = [
    ("plans", "Périodicités au semestre et au trimestre", plans),
    ("article-auto", "Article et tarifs d'Auto Liberté", article_auto),
    ("article-sante", "Article et tarifs de Santé Famille", article_sante),
    ("garanties-auto", "Garanties d'Auto Liberté", garanties_auto),
    ("garanties-sante", "Garanties de Santé Famille", garanties_sante),
    ("devis", "Devis semestriel de Coursiers du Golfe", devis),
    ("police", "Police au stade de la proposition", police),
    ("garde-habitation", "Produit habitation intact", garde_habitation),
]
