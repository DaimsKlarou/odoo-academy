"""Correcteur du lab analyse-ava-1 (exécuté par l'API, hors du lab).

Il vérifie des chiffres, des sections et la cohérence de la conclusion. Il ne note jamais le style.
Calculs et pièges : voir l'en-tête de solve.py.
"""

import html
import re
import unicodedata

SECTIONS = ("resume", "question", "donnees et limites", "constats", "causes", "consequences", "recommandations")
MOIS = [
    "janvier", "fevrier", "mars", "avril", "mai", "juin",
    "juillet", "aout", "septembre", "octobre", "novembre", "decembre",
]  # fmt: skip
NOMBRE = re.compile(r"-?\d[\d .,]*")

# Commandes clients confirmées, coûts oubliés corrigés (560 FCFA). Détail du calcul dans solve.py.
MARGE_T1, MARGE_T2 = 54_546_300, 46_306_440
TAUX_T1, TAUX_T2 = 41.36, 35.53
REMISES_T1, REMISES_T2 = 713_700, 1_600_560
VENTES = 262_225_740


# --- Lecture du rapport ---------------------------------------------------------------------------------------------
def _normal(texte):
    """Minuscules, sans accents, espaces simples, tirets et apostrophes unifiés."""
    texte = unicodedata.normalize("NFKD", texte.lower().replace("’", "'"))
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return re.sub(r"[\s\u00a0\u202f]+", " ", re.sub(r"[\u2010-\u2015\u2212]", "-", texte)).strip()


def _blocs(corps):
    """Lignes du texte, dans l'ordre : un paragraphe, un titre, un point de liste ou une ligne de tableau."""
    corps = re.sub(r"(?i)</t[dh]>", " ", corps or "")
    corps = re.sub(r"(?i)<br\s*/?>|</(p|h\d|li|div|tr|ul|ol|blockquote)>|<(p|h\d|li|ul|ol|table)\b[^>]*>", "\n", corps)
    lignes = html.unescape(re.sub(r"<[^>]+>", "", corps)).split("\n")
    return [x for x in map(_normal, lignes) if x]


def _rapport(ctx):
    articles = ctx.odoo.search_read(
        "knowledge.article",
        [("name", "ilike", "rapport d"), ("name", "ilike", "marge"), ("to_delete", "=", False)],
        ["body"],
        order="write_date desc, id desc",
        limit=1,
    )
    return _blocs(articles[0]["body"]) if articles else []


ABSENT = (False, "Aucun article de Connaissances dont le titre contient « Rapport d'analyse » et « marge ».")


def _apres(blocs, libelle):
    """Textes qui suivent le libellé : la fin de la ligne, ou la ligne suivante si elle est vide."""
    trouves = []
    for i, bloc in enumerate(blocs):
        if libelle in bloc:
            suite = bloc.split(libelle, 1)[1]
            suite = re.sub(r"^\s*\([^)]*\)", "", suite).strip(" :=-")
            trouves.append(suite or (blocs[i + 1] if i + 1 < len(blocs) else ""))
    return trouves


def _nombre(texte):
    trouve = NOMBRE.search(texte)
    if not trouve:
        return None
    brut = trouve[0].strip(" .,").replace(" ", "")
    decimales = re.fullmatch(r"(-?[\d.,]*?)[.,](\d{1,2})", brut)
    if decimales:
        return float(re.sub(r"[.,]", "", decimales[1]) + "." + decimales[2])
    return float(re.sub(r"[.,]", "", brut))


def _manquants(blocs, attendus):
    """Libellés absents, puis libellés dont le chiffre est faux. attendus : libellé -> (valeur, tolérance)."""
    absents, faux = [], []
    for libelle, (valeur, tolerance) in attendus.items():
        valeurs = [n for n in map(_nombre, _apres(blocs, _normal(libelle))) if n is not None]
        if not valeurs:
            absents.append(libelle)
        elif not any(abs(abs(n) - valeur) <= tolerance for n in valeurs):
            faux.append(libelle)
    return absents, faux


def _chiffres(ctx, attendus, conseil, bravo):
    blocs = _rapport(ctx)
    if not blocs:
        return ABSENT
    absents, faux = _manquants(blocs, attendus)
    if absents:
        return False, "Libellé absent du rapport, ou sans chiffre : " + ", ".join(absents) + "."
    if faux:
        return False, "Chiffre inexact : " + ", ".join(faux) + ". " + conseil
    return True, bravo


def _section(blocs, nom):
    """Contenu d'une section : du titre demandé jusqu'au titre suivant."""

    def titre(bloc):
        propre = re.sub(r"^[\d\s.)-]+", "", bloc).strip(" :.")
        return propre if propre in SECTIONS else None

    contenu, dedans = [], False
    for bloc in blocs:
        if titre(bloc):
            dedans = titre(bloc) == nom
        elif dedans:
            contenu.append(bloc)
    return " ".join(contenu)


def _echeances(texte):
    """Mois des dates de 2026 écrites après « échéance »."""
    mois = []
    for suite in texte.split("echeance")[1:]:
        chiffres = re.match(r"\D{0,12}(\d{1,2})[/.-](\d{1,2})[/.-](2026|26)\b", suite)
        lettres = re.match(rf"\D{{0,12}}(\d{{1,2}})(?:er)? ({'|'.join(MOIS)}) 2026", suite)
        if chiffres:
            mois.append(int(chiffres[2]))
        elif lettres:
            mois.append(MOIS.index(lettres[2]) + 1)
    return mois


# --- Contrôles ------------------------------------------------------------------------------------------------------
def couts_oublies(ctx):
    lignes = ctx.odoo.search_read(
        "sale.order.line",
        [
            ("order_id.state", "=", "sale"),
            ("order_id.date_order", ">=", "2026-02-01"),
            ("order_id.date_order", "<", "2026-03-01"),
            ("product_id.default_code", "=", "JUS-MAN"),
        ],
        ["purchase_price"],
    )
    vides = sum(not x["purchase_price"] for x in lignes)
    if vides:
        return False, f"{vides} ligne(s) de commande du 1er trimestre ont encore un coût à zéro."
    if len(lignes) != 20 or any(abs(x["purchase_price"] - 560) > 0.01 for x in lignes):
        return False, "Un coût corrigé diffère de celui des autres commandes du même article, le même mois."
    return True, "Les coûts oubliés sont corrigés à la source."


def marges(ctx):
    return _chiffres(
        ctx,
        {
            "Marge brute T1 2026": (MARGE_T1, MARGE_T1 * 0.005),
            "Marge brute T2 2026": (MARGE_T2, MARGE_T2 * 0.005),
            "Taux de marge T1 2026": (TAUX_T1, 0.2),
            "Taux de marge T2 2026": (TAUX_T2, 0.2),
        },
        "Vérifiez les statuts retenus, la période et les coûts, puis le diviseur du taux.",
        "Marges et taux des deux trimestres sont justes.",
    )


def remises(ctx):
    return _chiffres(
        ctx,
        {
            "Remises T1 2026": (REMISES_T1, REMISES_T1 * 0.005),
            "Remises T2 2026": (REMISES_T2, REMISES_T2 * 0.005),
        },
        "Il faut le montant total des remises des commandes confirmées, pas un pourcentage.",
        "La piste des remises est mesurée.",
    )


def article_touche(ctx):
    blocs = _rapport(ctx)
    if not blocs:
        return ABSENT
    noms = _apres(blocs, "article le plus touche")
    if not noms:
        return False, "Libellé absent du rapport : Article le plus touché."
    if not any("mangue" in x for x in noms):
        return False, "Un autre article explique une part bien plus grande de la baisse : classez-les par montant."
    return _chiffres(
        ctx,
        {"Baisse de marge de cet article": (6_600_000, 33_000)},
        "Comparez la marge de cet article entre les deux trimestres, une fois les coûts corrigés.",
        "Le bon article, avec le bon montant.",
    )


def preuve(ctx):
    blocs = _rapport(ctx)
    normal = [_nombre(x) for x in _apres(blocs, "cout matiere normal par bouteille")]
    if 560 in normal:
        return False, "Vous comparez au 1er trimestre, où d'autres prix étaient différents : restez dans le T2 2026."
    return _chiffres(
        ctx,
        {
            "Coût matière normal par bouteille": (565, 2),
            "Coût matière anormal par bouteille": (705, 2),
        },
        "Séparez les ordres du T2 2026 selon ce qu'ils consomment, puis divisez coût total par quantité produite.",
        "La comparaison à conditions égales est faite.",
    )


def surcout(ctx):
    return _chiffres(
        ctx,
        {"Surcoût du T2 2026": (6_300_000, 31_500)},
        "Ne comptez que les bouteilles produites par les ordres concernés, au 2e trimestre.",
        "Le surcoût est chiffré.",
    )


def cause(ctx):
    blocs = _rapport(ctx)
    if not blocs:
        return ABSENT
    phrases = _apres(blocs, "cause retenue")
    if not phrases:
        return False, "Libellé absent du rapport : Cause retenue."
    for phrase in phrases:
        matiere = re.search(r"tout[- ]venant", phrase)
        volume = re.search(r"kilo|\bkg\b|quantite|rendement|consomm|davantage|2[,.]5|plus de (fruit|mangue)", phrase)
        if matiere and volume:
            return True, "La cause écrite correspond à ce que montrent les données."
    return False, "La phrase doit nommer ce qui a changé en avril dans l'atelier, et dire pourquoi cela coûte plus."


def sections(ctx):
    blocs = _rapport(ctx)
    if not blocs:
        return ABSENT
    vides = [x for x in SECTIONS if len(_section(blocs, x)) < 40]
    if vides:
        return False, "Section absente ou presque vide : " + ", ".join(vides) + "."
    if "remise" not in _section(blocs, "causes"):
        return False, "La section Causes doit dire pourquoi les remises ne sont pas la cause principale."
    return True, "Les sept sections sont remplies."


def recommandation(ctx):
    blocs = _rapport(ctx)
    if not blocs:
        return ABSENT
    texte = _section(blocs, "recommandations")
    if not re.search(r"responsable ?: ?\w", texte):
        return False, "Dans Recommandations, une action doit porter « Responsable : » suivi d'une fonction."
    if not any(mois >= 7 for mois in _echeances(texte)):
        return False, "Dans Recommandations, écrivez « Échéance : » avec une date du 2e semestre 2026 (ex. 15/09/2026)."
    return True, "Une action a un responsable et une échéance."


def garde_ventes(ctx):
    lignes = ctx.odoo.search_read(
        "sale.order.line", [("order_id.state", "=", "sale")], ["price_subtotal", "product_uom_qty"]
    )
    total = sum(x["price_subtotal"] for x in lignes)
    if len(lignes) != 480 or abs(total - VENTES) > 1 or sum(x["product_uom_qty"] for x in lignes) != 316_800:
        return False, "Des commandes ont été ajoutées, annulées ou modifiées au-delà des coûts oubliés."
    return True, "Les commandes clients sont intactes."


def garde_atelier(ctx):
    fabriques = ctx.odoo.search_count("mrp.production", [("state", "=", "done")])
    achats = ctx.odoo.search_count("purchase.order", [("state", "=", "purchase")])
    if (fabriques, achats) != (42, 15):
        return False, "Des ordres de fabrication ou des commandes fournisseurs ont été ajoutés ou annulés."
    return True, "La fabrication et les achats sont intacts."


CHECKS = [
    ("couts", "Coûts oubliés corrigés dans Odoo", couts_oublies),
    ("marges", "Marges et taux des deux trimestres", marges),
    ("remises", "Remises mesurées", remises),
    ("article", "Article le plus touché", article_touche),
    ("preuve", "Comparaison à conditions égales", preuve),
    ("surcout", "Surcoût du 2e trimestre", surcout),
    ("cause", "Cause cohérente avec les données", cause),
    ("sections", "Rapport complet", sections),
    ("recommandation", "Action avec responsable et échéance", recommandation),
    ("garde-ventes", "Commandes clients intactes", garde_ventes),
    ("garde-atelier", "Achats et fabrication intacts", garde_atelier),
]
