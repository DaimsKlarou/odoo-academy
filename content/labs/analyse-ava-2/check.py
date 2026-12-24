"""Correcteur du lab analyse-ava-2 (exécuté par l'API, hors du lab).

Il vérifie des chiffres, des sections, des tâches et la cohérence de la conclusion. Il ne note jamais le style.
Calculs et pièges : voir l'en-tête de solve.py.
"""

import html
import re
import unicodedata

SECTIONS = (
    "question", "constat", "cause", "consequence", "recommandations", "verification de l'assistant", "limites",
)  # fmt: skip
NOMBRE = re.compile(r"-?\d[\d .,]*")
ORGANISMES = [("journal_id.code", "=", "FORG"), ("move_type", "=", "out_invoice"), ("state", "=", "posted")]

# Valeurs après le rapprochement du paiement oublié. Détail du calcul dans solve.py.
FACTURE = 67_906_000
CREANCES = 23_259_000
DELAI = 62.0  # 23 259 000 / 67 906 000 x 181 jours
PART_ORGANISMES, PART_PARTICULIERS = 69.5, 4.9
SANS_NUMERO, VIDES, OUVERT_SANS_NUMERO = 42, 28, 10_225_000
IMPAYE_SANS, IMPAYE_AVEC = 40.4, 4.3
PART_SOIR = 85.7
PAIEMENTS = 196


# --- Lecture de la note ---------------------------------------------------------------------------------------------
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


def _note(ctx):
    articles = ctx.odoo.search_read(
        "knowledge.article",
        [
            ("name", "ilike", "note de synth"),
            "|",
            ("name", "ilike", "créance"),
            ("name", "ilike", "creance"),
            ("to_delete", "=", False),
        ],
        ["body"],
        order="write_date desc, id desc",
        limit=1,
    )
    return _blocs(articles[0]["body"]) if articles else []


ABSENTE = (False, "Aucun article de Connaissances dont le titre contient « Note de synthèse » et « créances ».")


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


def _chiffres(ctx, attendus, conseil, bravo):
    """attendus : libellé -> (valeur, tolérance)."""
    blocs = _note(ctx)
    if not blocs:
        return ABSENTE
    absents, faux = [], []
    for libelle, (valeur, tolerance) in attendus.items():
        valeurs = [n for n in map(_nombre, _apres(blocs, _normal(libelle))) if n is not None]
        if not valeurs:
            absents.append(libelle)
        elif not any(abs(abs(n) - valeur) <= tolerance for n in valeurs):
            faux.append(libelle)
    if absents:
        return False, "Libellé absent de la note, ou sans chiffre : " + ", ".join(absents) + "."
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


# --- Contrôles ------------------------------------------------------------------------------------------------------
def paiement(ctx):
    lignes = ctx.odoo.search_read(
        "account.move.line",
        [
            ("partner_id.name", "=", "Transit de la Baie"),
            ("parent_state", "=", "posted"),
            ("account_id.account_type", "=", "asset_receivable"),
            ("reconciled", "=", False),
        ],
        ["amount_residual", "move_type"],
    )
    if any(x["amount_residual"] < 0 for x in lignes):
        return False, "Le paiement de Transit de la Baie est toujours disponible : il n'est relié à aucune facture."
    mars = ctx.odoo.search_read(
        "account.move", [("ref", "=", "BC-0912"), ("move_type", "=", "out_invoice")], ["amount_residual", "state"]
    )
    if len(mars) != 1 or mars[0]["state"] != "posted" or mars[0]["amount_residual"]:
        return False, "La facture de mars de Transit de la Baie n'est pas réglée par ce paiement."
    return True, "La facture de mars est réglée par le paiement d'avril."


def creances(ctx):
    return _chiffres(
        ctx,
        {
            "Créances ouvertes au 30/06/2026": (CREANCES, CREANCES * 0.005),
            "Délai de paiement global": (DELAI, 1),
        },
        "Partez du montant dû des factures comptabilisées, une fois le paiement oublié rapproché.",
        "Le total et le délai sont justes.",
    )


def assistant(ctx):
    blocs = _note(ctx)
    reussi, detail = _chiffres(
        ctx,
        {
            "Part des organismes dans les créances": (PART_ORGANISMES, 1),
            "Part des particuliers dans les créances": (PART_PARTICULIERS, 1),
        },
        "Ces parts se calculent en montant ouvert, pas en nombre de factures.",
        "L'affirmation de l'assistant est vérifiée en montant.",
    )
    if reussi and len(_section(blocs, "verification de l'assistant")) < 40:
        return False, "La section « Vérification de l'assistant » doit dire ce qui est exact et ce qui ne l'est pas."
    return reussi, detail


def numeros(ctx):
    blocs = _note(ctx)
    nombres = [_nombre(x) for x in _apres(blocs, "factures d'organismes sans numero valable")]
    if VIDES in nombres:
        return False, "Vous n'avez compté que les références vides : regardez aussi ce qui est écrit dans les autres."
    return _chiffres(
        ctx,
        {
            "Factures d'organismes sans numéro valable": (SANS_NUMERO, 0),
            "Montant ouvert sans numéro valable": (OUVERT_SANS_NUMERO, OUVERT_SANS_NUMERO * 0.005),
        },
        "Le nombre porte sur toutes les factures d'organismes, payées ou non ; le montant, sur ce qui reste dû.",
        "Tous les numéros manquants sont comptés.",
    )


def preuve(ctx):
    return _chiffres(
        ctx,
        {
            "Part impayée sans numéro valable": (IMPAYE_SANS, 1),
            "Part impayée avec numéro valable": (IMPAYE_AVEC, 1),
        },
        "Gardez les factures d'organismes de janvier à avril, et divisez le montant ouvert par le montant facturé.",
        "Les factures du même âge sont comparées.",
    )


def poste(ctx):
    return _chiffres(
        ctx,
        {"Part du poste Accueil soir": (PART_SOIR, 1)},
        "Il s'agit d'une part en nombre, parmi les seules factures d'organismes sans numéro valable.",
        "L'origine de la saisie est localisée.",
    )


def cause(ctx):
    blocs = _note(ctx)
    if not blocs:
        return ABSENTE
    phrases = _apres(blocs, "cause retenue")
    if not phrases:
        return False, "Libellé absent de la note : Cause retenue."
    for phrase in phrases:
        manque = re.search(r"numero|prise en charge|\bpec\b|reference", phrase)
        if manque and re.search(r"organisme|mutuelle|assurance", phrase):
            return True, "La cause écrite correspond à ce que montrent les données."
    return False, "La phrase doit nommer le type de payeur concerné et ce qui manque sur ses factures."


def sections(ctx):
    blocs = _note(ctx)
    if not blocs:
        return ABSENTE
    vides = [x for x in SECTIONS if len(_section(blocs, x)) < 40]
    if vides:
        return False, "Section absente ou presque vide : " + ", ".join(vides) + "."
    mots = sum(len(x.split()) for x in blocs)
    if mots > 600:
        return False, f"La note compte {mots} mots : le directeur a demandé 600 mots au plus."
    return True, "Les sept sections sont remplies et la note reste courte."


def plan(ctx):
    taches = ctx.odoo.search_read(
        "project.task",
        [("project_id.name", "ilike", "plan d'action"), ("parent_id", "=", False)],
        ["name", "user_ids", "date_deadline", "description"],
    )
    if len(taches) < 3:
        return False, f"Le projet « Plan d'action — créances » compte {len(taches)} tâche(s) : il en faut trois."
    completes = []
    for tache in taches:
        texte = _normal(re.sub(r"<[^>]+>", " ", tache["description"] or ""))
        limite = (tache["date_deadline"] or "")[:10]
        if tache["user_ids"] and "2026-07-01" <= limite <= "2026-09-30" and re.search(r"indicateur ?: ?\w", texte):
            completes.append(_normal(tache["name"]) + " " + texte)
    if len(completes) < 3:
        return False, (
            f"{len(completes)} tâche(s) complète(s) sur 3 : il faut une personne assignée, une date limite entre le "
            "01/07/2026 et le 30/09/2026, et « Indicateur : » dans la description."
        )
    if not any(re.search(r"prise en charge|numero|\bpec\b|reference", x) for x in completes):
        return False, "Aucune tâche ne traite la cause retenue."
    return True, "Le plan d'action est complet et traite la cause."


def garde_factures(ctx):
    factures = ctx.odoo.search_read(
        "account.move", [("move_type", "=", "out_invoice"), ("state", "=", "posted")], ["amount_total"]
    )
    if len(factures) != 308 or round(sum(x["amount_total"] for x in factures)) != FACTURE:
        return False, "Des factures ont été ajoutées, annulées ou modifiées : l'analyse ne demande pas d'y toucher."
    return True, "Les 308 factures sont intactes."


def garde_numeros(ctx):
    valables = ctx.odoo.search_count("account.move", [*ORGANISMES, ("ref", "=like", "PEC-%")])
    if valables != 120 - SANS_NUMERO:
        return False, "Des numéros de prise en charge ont été ajoutés ou effacés : seul l'organisme peut les donner."
    return True, "Aucun numéro n'a été inventé."


def garde_impayes(ctx):
    paiements = ctx.odoo.search_count("account.payment", [("state", "not in", ["draft", "canceled", "rejected"])])
    avoirs = ctx.odoo.search_count("account.move", [("move_type", "=", "out_refund")])
    if paiements != PAIEMENTS or avoirs:
        return False, "Un paiement ou un avoir a été ajouté ou annulé : les créances ne reflètent plus la réalité."
    return True, "Aucun paiement fictif."


CHECKS = [
    ("paiement", "Paiement oublié relié à sa facture", paiement),
    ("creances", "Créances et délai de paiement", creances),
    ("assistant", "Affirmation de l'assistant vérifiée", assistant),
    ("numeros", "Numéros manquants comptés", numeros),
    ("preuve", "Comparaison à âge égal", preuve),
    ("poste", "Origine de la saisie", poste),
    ("cause", "Cause cohérente avec les données", cause),
    ("sections", "Note complète et courte", sections),
    ("plan", "Plan d'action dans le projet", plan),
    ("garde-factures", "Factures intactes", garde_factures),
    ("garde-numeros", "Aucun numéro inventé", garde_numeros),
    ("garde-impayes", "Aucun paiement fictif", garde_impayes),
]
