"""Correcteur du lab kpi-ava-1 (exécuté par l'API, hors du lab).

Novembre 2026, après les deux corrections attendues dans Odoo :
- piège 1 : le dossier GRP-0447 (60 nuitées, Assinie) est confirmé deux fois, un exemplaire doit être annulé ;
- piège 2 : le gasoil d'Assinie n'est affecté à aucun hôtel, il manque son compte analytique.
Autres pièges, à traiter par les filtres : devis, annulations, nuitées offertes, petits déjeuners, chambres en travaux,
avoir du fournisseur d'électricité, facture en brouillon, eau, taxes, factures pas encore échues, avoir client.
Le style des textes n'est jamais noté : seulement les rubriques, les chiffres (tolérance de 0,5 %) et les conclusions.
"""

import ast
import html
import re

NUITEES = 1594  # Plateau 864, Assinie 262, Yamoussoukro 468
DIRECTES = 709
VENTES = 68_594_000  # nuitées vendues, hors taxes
ENERGIE = 8_950_000  # Plateau 4 500 000, Assinie 1 850 000, Yamoussoukro 2 600 000 (hors taxes, avoir déduit)
CREANCES = 3_927_000  # Plateau 2 216 000, Assinie 590 000, Yamoussoukro 1 121 000 (toutes taxes comprises)
DISPONIBLES = (40 + 19 + 30) * 30

# Code : valeur du groupe, objectif à citer, objectif atteint, hôtel le moins bon, responsable qui peut agir.
INDICATEURS = {
    "I01": (NUITEES / DISPONIBLES * 100, 65, False, "Assinie", ("Adou",)),
    "I02": (VENTES / NUITEES, 42_000, True, "Yamoussoukro", ("Gbané",)),
    "I05": (DIRECTES / NUITEES * 100, 50, False, "Plateau", ("Adou",)),
    "I06": (ENERGIE / NUITEES, 6_500, True, "Assinie", ("Tano",)),
    "I08": (CREANCES, 3_000_000, False, "Plateau", ("Kassi",)),
    "I10": (VENTES / DISPONIBLES, None, None, "Yamoussoukro", ("Adou", "Gbané")),
}
# Une orientation de la note stratégique : l'indicateur qui la mesure.
ORIENTATIONS = {"I01": "1", "I02": "2", "I05": "3", "I06": "4", "I08": "5"}
ECARTES = {
    "I03": "la direction écrit que ce chiffre seul ne la guide plus",
    "I04": "la direction l'a laissé de côté, et Odoo ne le connaît pas",
    "I07": "la donnée n'existe pas encore",
    "I09": "la restauration n'est pas une priorité",
}
HOTELS = ("Plateau", "Assinie", "Yamoussoukro")
RUBRIQUES = ("définition", "formule", "source", "fréquence", "seuil", "responsable")
RYTHMES = ("jour", "quotidien", "hebdo", "semaine", "mensuel", "mois", "trimestr")
REFERENCE = "GRP-0447"


# --- Lecture des articles -------------------------------------------------------------------------------------------


def _texte(corps):
    """Texte d'un article, une ligne par bloc."""
    texte = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h[1-6]|t[rdh]|blockquote|pre)>", "\n", corps or "")
    texte = html.unescape(re.sub(r"<[^>]+>", " ", texte))
    texte = re.sub(r"[\u200b\ufeff]", "", texte)
    return "\n".join(re.sub(r"\s+", " ", ligne).strip() for ligne in texte.split("\n") if ligne.strip())


def _articles(client, domaine):
    return client.search_read(
        "knowledge.article",
        [("is_template", "=", False), ("to_delete", "=", False), *domaine],
        ["name", "body"],
        order="id",
    )


def _fiches(ctx):
    """{code: [articles dont le titre commence par ce code]}"""
    fiches = {}
    for article in _articles(ctx.odoo, [("name", "=ilike", "I%")]):
        trouve = re.match(r"\s*(I\d\d)(?!\d)", (article["name"] or "").upper())
        if trouve:
            fiches.setdefault(trouve[1], []).append(article)
    return fiches


def _retenus(ctx):
    return sorted(code for code in _fiches(ctx) if code in INDICATEURS)


def _rubriques(texte):
    """{rubrique: contenu}, chaque rubrique commençant une ligne."""
    mots = "|".join(RUBRIQUES)
    fin = r"\b\s*(?:[:–—-]|$)"  # « Source : … », ou « Source » seul sur sa ligne (titre, cellule de tableau)
    motif = rf"(?ims)^\W*({mots}){fin}(.*?)(?=^\W*(?:{mots}){fin}|\Z)"
    contenu = {}
    for nom, valeur in re.findall(motif, texte):
        contenu.setdefault(nom.lower(), re.sub(r"\s+", " ", valeur).strip(" :-–"))
    return contenu


def _nombres(texte):
    """Nombres écrits dans un texte, avec ou sans séparateur de milliers ; les deux lectures d'un cas ambigu."""
    trouves = []
    for brut in re.findall(r"\d+(?:[ .,]\d{3})+(?:[.,]\d+)?(?!\d)|\d+(?:[.,]\d+)?", texte):
        milliers = re.match(r"(\d+(?:[ .,]\d{3})+)(?:[.,](\d+))?$", brut)
        if milliers:
            trouves.append(float(re.sub(r"[ .,]", "", milliers[1]) + "." + (milliers[2] or "0")))
        if re.match(r"\d+(?:[.,]\d+)?$", brut):
            trouves.append(float(brut.replace(",", ".")))
    return trouves


def _contient(texte, valeur, tolerance=0.005):
    return any(abs(n - valeur) <= abs(valeur) * tolerance for n in _nombres(texte))


def _tableau(ctx):
    """Ligne du tableau de bord de chaque code, jusqu'au code suivant, ou None si l'article n'existe pas."""
    articles = _articles(ctx.odoo, [("name", "ilike", "tableau de bord du directeur")])
    if not articles:
        return None
    lignes = {}
    for article in articles:
        morceaux = re.split(r"\b(I\d\d)\b", _texte(article["body"]))
        for code, suite in zip(morceaux[1::2], morceaux[2::2], strict=True):
            lignes[code] = f"{lignes.get(code, '')} {suite}"
    return lignes


SANS_TABLEAU = "Aucun article dont le titre contient « Tableau de bord du directeur »."
SANS_FICHE = "Aucune fiche pour l'instant : le titre de l'article doit commencer par le code de l'indicateur."


# --- Contrôles ------------------------------------------------------------------------------------------------------


def dossier_double(ctx):
    lignes = ctx.odoo.search_read(
        "sale.order", [("client_order_ref", "=", REFERENCE)], ["state", "amount_untaxed"]
    )
    if len(lignes) < 2:
        return False, "Une commande a disparu : une erreur se corrige sans rien supprimer."
    confirmees = [x for x in lignes if x["state"] == "sale"]
    if len(confirmees) > 1:
        return False, "Un séjour est compté deux fois en novembre. Relisez ce que le vocabulaire dit des dossiers."
    if not confirmees or round(confirmees[0]["amount_untaxed"]) != 60 * PRIX_GROUPE:
        return False, "Le séjour de groupe a bien eu lieu une fois : il doit rester une commande confirmée intacte."
    return True, "Le séjour de groupe n'est plus compté qu'une fois."


def charge_affectee(ctx):
    lignes = ctx.odoo.search_read(
        "account.move.line",
        [
            ("parent_state", "=", "posted"),
            ("account_id.code", "in", ["605100", "605200", "605300"]),
            ("date", ">=", "2026-11-01"),
            ("date", "<=", "2026-11-30"),
        ],
        ["name", "analytic_distribution"],
    )
    hotels = {str(x["id"]): x["name"] for x in ctx.odoo.search_read("account.analytic.account", [], ["name"])}
    for ligne in lignes:
        parts = ligne["analytic_distribution"] or {}
        if not parts:
            return False, "Une charge de novembre n'est affectée à aucun hôtel : le coût par hôtel est faux."
        attendu = next(h for h in HOTELS if h in ligne["name"])
        noms = [hotels.get(i, "") for cle in parts for i in cle.split(",")]
        if len(parts) != 1 or round(sum(parts.values())) != 100 or not any(attendu in n for n in noms):
            return False, "Une charge de novembre n'est pas affectée en totalité à l'hôtel nommé sur sa facture."
    return True, "Chaque charge de novembre est affectée à son hôtel."


def choix(ctx):
    fiches = _fiches(ctx)
    if not fiches:
        return False, SANS_FICHE
    for code, raison in ECARTES.items():
        if code in fiches:
            return False, f"{code} ne devrait pas monter chez le directeur : {raison}."
    inconnus = [code for code in fiches if code not in INDICATEURS]
    if inconnus:
        return False, f"{', '.join(inconnus)} : ce code n'est pas dans la liste des demandes."
    manque = [numero for code, numero in ORIENTATIONS.items() if code not in fiches]
    if manque:
        return False, f"Aucun indicateur retenu ne mesure directement : orientation {', '.join(manque)}."
    return True, f"{len(fiches)} indicateurs retenus, toutes les orientations sont couvertes."


def _defaut_fiche(code, texte):
    rubriques = _rubriques(texte)
    vides = [r for r in RUBRIQUES if not rubriques.get(r)]
    if vides:
        return f"rubrique absente ou vide ({', '.join(vides)})"
    if len(rubriques["définition"]) < 25 or len(rubriques["formule"]) < 10 or len(rubriques["source"]) < 10:
        return "définition, formule ou source trop courte pour que quelqu'un d'autre retrouve le chiffre"
    if not any(r in rubriques["fréquence"].lower() for r in RYTHMES):
        return "la fréquence ne dit pas à quel rythme le chiffre est lu"
    _, objectif, _, _, responsables = INDICATEURS[code]
    if not _nombres(rubriques["seuil"]):
        return "le seuil n'est pas chiffré"
    if objectif and not _contient(rubriques["seuil"], objectif, 0):
        return "le seuil n'est pas celui de la note stratégique"
    if not any(nom.lower() in rubriques["responsable"].lower() for nom in responsables):
        return "le responsable n'est pas la personne qui peut agir, d'après « Qui fait quoi »"
    return None


def fiches_completes(ctx):
    fiches = _fiches(ctx)
    retenus = _retenus(ctx)
    if not retenus:
        return False, SANS_FICHE
    for code in retenus:
        defauts = [_defaut_fiche(code, _texte(a["body"])) for a in fiches[code]]
        if all(defauts):
            return False, f"{code} : {defauts[0]}."
    if len(retenus) < 5:
        return False, "Les fiches écrites sont complètes, mais il en faut au moins cinq."
    return True, f"{len(retenus)} fiches complètes, avec le bon seuil et le bon responsable."


# Écrans acceptés pour chaque source : modèle -> mesure.
NUITS = {"sale.report": "product_uom_qty", "sale.order.line": "product_uom_qty"}
CHARGES = {
    "account.move.line": "balance",
    "account.invoice.report": "price_subtotal",
    "account.analytic.line": "amount",
}
DUS = {"account.move": "amount_residual", "account.move.line": "amount_residual"}


def _litteral(texte, defaut):
    try:
        return ast.literal_eval(texte or "") or defaut
    except (ValueError, SyntaxError):
        return None


def _domaine_ecran(ctx, favori):
    """Filtre fixe de l'écran où le favori a été enregistré (il s'ajoute toujours au favori)."""
    if not favori["action_id"]:
        return []
    action = favori["action_id"][0] if isinstance(favori["action_id"], list) else favori["action_id"]
    rows = ctx.odoo.search_read("ir.actions.act_window", [("id", "=", action)], ["domain"])
    return list(_litteral(rows[0]["domain"], []) or []) if rows else []


def _defaut_favori(ctx, code, favori):
    ecrans = CHARGES if code == "I06" else DUS if code == "I08" else NUITS
    modele = favori["model_id"]
    if modele not in ecrans:
        return "la recherche n'est pas sur un écran qui montre les documents du calcul"
    domaine = _litteral(favori["domain"], [])
    if domaine is None:
        return "la période dépend du jour où l'on ouvre la recherche, choisissez une période fixe"
    domaine = _domaine_ecran(ctx, favori) + [tuple(x) if isinstance(x, list) else x for x in domaine]
    mesure = f"{ecrans[modele]}:sum"
    [ligne] = ctx.odoo.call(modele, "formatted_read_group", domain=domaine, groupby=[], aggregates=[mesure])
    total = abs(round(ligne[mesure] or 0))
    attendus = {"I06": [ENERGIE], "I08": [CREANCES], "I05": [DIRECTES]}.get(code, [NUITEES])
    if code == "I05" and "source_id" in (favori["context"] or ""):
        attendus = [DIRECTES, NUITEES]  # toutes les nuitées, réparties par origine
    if total not in attendus:
        return "le total de la recherche n'est pas le bon, relisez le vocabulaire du groupe"
    if favori["user_ids"]:
        return "la recherche est juste, mais elle n'est pas partagée avec toute l'équipe"
    return None


def favoris(ctx):
    retenus = _retenus(ctx)
    if not retenus:
        return False, SANS_FICHE
    rows = ctx.odoo.search_read(
        "ir.filters",
        [("name", "ilike", "I")],
        ["name", "model_id", "domain", "context", "user_ids", "action_id"],
        order="id",
    )
    for code in retenus:
        siens = [r for r in rows if re.search(rf"\b{code}\b", r["name"].upper())]
        if not siens:
            return False, f"{code} : aucune recherche enregistrée ne porte ce code."
        defauts = [_defaut_favori(ctx, code, r) for r in siens]
        if all(defauts):
            return False, f"{code} : {defauts[-1]}."
    if len(retenus) < 5:
        return False, "Les recherches sont justes, mais il manque des indicateurs."
    return True, "Chaque indicateur a sa recherche partagée, avec le bon total."


def _lignes_retenues(ctx):
    """(message d'erreur, lignes) du tableau de bord : une ligne par fiche, et rien d'autre."""
    lignes = _tableau(ctx)
    if lignes is None:
        return SANS_TABLEAU, {}
    retenus = _retenus(ctx)
    absents = [code for code in retenus if code not in lignes]
    if absents or len(retenus) < 5:
        return f"Le tableau de bord doit avoir une ligne par fiche ({', '.join(absents) or 'cinq au moins'}).", {}
    surplus = sorted(set(lignes) - set(retenus))
    if surplus:
        return f"Le tableau de bord cite {', '.join(surplus)}, qui n'a pas de fiche.", {}
    return None, {code: lignes[code] for code in retenus}


def valeurs(ctx):
    erreur, lignes = _lignes_retenues(ctx)
    if erreur:
        return False, erreur
    faux = [code for code, ligne in lignes.items() if not _contient(ligne, INDICATEURS[code][0])]
    if faux:
        return False, f"Valeur du groupe absente ou inexacte : {', '.join(faux)}. Relisez les définitions."
    return True, "Toutes les valeurs du groupe sont exactes."


def _hotels_cites(ligne):
    suite = re.split(r"(?i)surveiller", ligne)
    apres = suite[1].strip(" :–-\n").split("\n")[0] if len(suite) > 1 else ""
    return [h for h in HOTELS if h.lower() in apres.lower()]


def conclusions(ctx):
    erreur, lignes = _lignes_retenues(ctx)
    if erreur:
        return False, erreur
    for code, ligne in lignes.items():
        _, objectif, atteint, hotel, _ = INDICATEURS[code]
        if objectif:
            if not _contient(ligne, objectif, 0):
                return False, f"{code} : l'objectif de la note stratégique n'est pas sur la ligne."
            if "atteint" not in ligne.lower():
                return False, f"{code} : la ligne ne dit pas si l'objectif est atteint."
            nie = re.search(r"(?i)\b(non|pas)\s+(encore\s+)?atteint|n[’']est\s+pas\s+atteint", ligne) is not None
            if nie == atteint:
                return False, f"{code} : la conclusion ne correspond pas à la valeur et à l'objectif."
        if _hotels_cites(ligne) != [hotel]:
            return False, f"{code} : l'hôtel à surveiller manque ou n'est pas le bon. Comparez les trois hôtels."
    return True, "Objectifs, conclusions et hôtels à surveiller sont justes."


def lecture(ctx):
    directeur = ctx.as_user("a.kragbe")
    lisibles = {a["id"] for a in _articles(directeur, [])}
    tableau = _articles(ctx.odoo, [("name", "ilike", "tableau de bord du directeur")])
    if not tableau:
        return False, SANS_TABLEAU
    if not any(a["id"] in lisibles for a in tableau):
        return False, "M. Kragbé ne peut pas ouvrir le tableau de bord avec son compte."
    fiches = _fiches(ctx)
    caches = [code for code in _retenus(ctx) if not any(a["id"] in lisibles for a in fiches[code])]
    if caches or not fiches:
        return False, f"M. Kragbé ne peut pas lire les fiches ({', '.join(caches) or 'aucune fiche'})."
    return True, "M. Kragbé lit le tableau de bord et les fiches avec son compte."


def documents_intacts(ctx):
    for modele, champ, domaine, nombre, total in DOCUMENTS:
        rows = ctx.odoo.search_read(modele, domaine, [champ])
        if len(rows) != nombre or round(sum(r[champ] for r in rows)) != total:
            return False, "Un document juste a été modifié, annulé ou supprimé : commande, facture ou avoir."
    return True, "Les documents justes n'ont pas bougé."


PRIX_GROUPE = 47_000
AUTRES = ["|", ("client_order_ref", "=", False), ("client_order_ref", "!=", REFERENCE)]
FACTURES = [("move_type", "in", ["out_invoice", "out_refund", "in_invoice", "in_refund"])]
# Nombre et montant des documents livrés avec le lab, hors dossier saisi deux fois.
DOCUMENTS = [
    ("sale.order", "amount_untaxed", [("state", "=", "sale"), *AUTRES], 324, 99_986_000),
    ("sale.order", "amount_untaxed", [("state", "!=", "sale"), *AUTRES], 14, 4_076_000),
    ("account.move", "amount_total", [*FACTURES, ("state", "=", "posted")], 37, 37_156_000),
    ("account.move", "amount_residual", [*FACTURES, ("state", "=", "posted")], 37, 35_832_000),
]

CHECKS = [
    ("dossier", "Séjour compté une seule fois", dossier_double),
    ("affectation", "Charges affectées à leur hôtel", charge_affectee),
    ("choix", "Indicateurs choisis d'après la stratégie", choix),
    ("fiches", "Fiches d'indicateur complètes", fiches_completes),
    ("sources", "Recherches partagées, une par indicateur", favoris),
    ("valeurs", "Valeurs de novembre 2026", valeurs),
    ("conclusions", "Objectifs et hôtels à surveiller", conclusions),
    ("lecture", "Articles lisibles par le directeur", lecture),
    ("garde-documents", "Documents justes intacts", documents_intacts),
]
