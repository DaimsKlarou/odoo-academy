"""Correcteur du lab transit-deb-1 (exécuté par l'API, hors du lab). Aucun contrôle ne dépend de la date du jour.

Papeterie : IMP-2026-044, en mer, attendu le 22/12/2026. Froid : IMP-2026-046, RFCV à corriger, pas de bon à enlever.
Meubles : IMP-2026-043, conteneur déchargé le 08/12/2026 + 10 jours de franchise = 18/12/2026.
"""

import re
import unicodedata
from html import unescape

ETATS = {
    "IMP-2026-031": "clos",
    "IMP-2026-041": "livre",
    "IMP-2026-043": "livre",
    "IMP-2026-044": "mer",
    "IMP-2026-046": "arrive",
    "IMP-2026-047": "mer",
}
# conteneur : (déchargé, sorti, vide rendu, franchise)
CONTENEURS = {
    "LGNU4102731": ("2026-09-14", "2026-09-19", "2026-09-22", 10),
    "LGNU5203161": (False, False, False, 10),
    "LGNU5209473": ("2026-11-20", "2026-11-26", "2026-11-28", 10),
    "LGNU6304259": ("2026-12-11", False, False, 10),
    "LGNU6311900": ("2026-12-11", False, False, 10),
    "LGNU7028469": ("2026-12-08", "2026-12-11", False, 10),
    "LGNU7182535": ("2026-12-04", "2026-12-09", "2026-12-12", 10),
    "LGNU8150640": (False, False, False, 10),
}


def _simple(texte):
    """Texte sans balises, sans accents, en minuscules."""
    texte = unescape(re.sub(r"<[^>]+>", "\n", texte or ""))
    texte = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in texte if not unicodedata.combining(c)).lower()


def _reponse(ctx, numero):
    """Dernière note du dossier qui contient une ligne « Réponse : … » : (oui/non, texte complet)."""
    dossiers = ctx.odoo.search_read("x_dossier", [("x_name", "=", numero)], ["id"])
    if not dossiers:
        return None
    notes = ctx.odoo.search_read(
        "mail.message",
        [("model", "=", "x_dossier"), ("res_id", "=", dossiers[0]["id"])],
        ["body"],
        order="id desc",
    )
    for note in notes:
        texte = _simple(note["body"])
        trouve = re.search(r"reponse\s*:\s*(oui|non)\b", texte)
        if trouve and not re.search(r"reponse\s*:\s*oui\s+ou\s+non", texte):
            return trouve[1], texte
    return None


def _date(texte, jour):
    """La date de décembre 2026 est-elle écrite, sous une forme courante ?"""
    compact = re.sub(r"\s+", " ", texte)
    formes = rf"\b{jour} ?[/.-] ?12\b|\b2026-12-{jour}\b|\b{jour} decembre\b"
    return bool(re.search(formes, compact))


def reponse_papeterie(ctx):
    reponse = _reponse(ctx, "IMP-2026-044")
    if not reponse:
        if _reponse(ctx, "IMP-2026-031"):
            return False, "Votre réponse est sur un ancien dossier de la papeterie : partez du numéro de conteneur."
        return False, "Aucune note avec une ligne « Réponse : OUI » ou « Réponse : NON » sur le dossier de M. Tanoh."
    if reponse[0] != "non":
        return False, "M. Tanoh : regardez l'état du dossier et si une arrivée réelle est notée."
    if not re.search(r"\bmer\b|navire|bateau|route|pas (encore )?arrive|navigu|voyage|travers", reponse[1]):
        return False, "M. Tanoh : le motif doit dire où se trouve son conteneur."
    if not _date(reponse[1], 22):
        return False, "M. Tanoh : la date d'arrivée prévue manque ou n'est pas la bonne."
    return True, "M. Tanoh : conteneur en mer, attendu le 22/12/2026."


def reponse_froid(ctx):
    reponse = _reponse(ctx, "IMP-2026-046")
    if not reponse:
        if _reponse(ctx, "IMP-2026-041"):
            return False, "Votre réponse est sur un dossier déjà livré : Mme Doumbia parle de ses réfrigérateurs."
        return False, "Aucune note avec une ligne « Réponse : OUI » ou « Réponse : NON » sur le dossier de Mme Doumbia."
    if reponse[0] != "non":
        return False, "Mme Doumbia : au port ne veut pas dire libre. Cherchez l'autorisation de sortie."
    if "rfcv" not in reponse[1] and "rapport final" not in reponse[1]:
        return False, "Mme Doumbia : remontez à la cause. Quel document l'équipe doit-elle reprendre en premier ?"
    return True, "Mme Doumbia : pas d'enlèvement, le RFCV est à corriger."


def reponse_meubles(ctx):
    reponse = _reponse(ctx, "IMP-2026-043")
    if not reponse:
        return False, "Aucune note avec une ligne « Réponse : OUI » ou « Réponse : NON » sur le dossier de M. Lobé."
    if _date(reponse[1], 14) and not _date(reponse[1], 18):
        return False, "M. Lobé : vous avez lu la ligne de l'autre conteneur, celui qui est déjà rendu."
    if _date(reponse[1], 21) and not _date(reponse[1], 18):
        return False, "M. Lobé : relisez à partir de quel événement la franchise se compte."
    if not _date(reponse[1], 18):
        return False, "M. Lobé : le dernier jour gratuit manque ou est faux. Reprenez la règle de comptage du message."
    if reponse[0] != "oui":
        return False, "M. Lobé : votre date est bonne, comparez-la avec le jour qu'il propose."
    return True, "M. Lobé : le conteneur peut être rendu sans frais jusqu'au 18/12/2026."


def garde_dossiers(ctx):
    dossiers = ctx.odoo.search_read("x_dossier", [], ["x_name", "x_etat", "x_date_arrivee_prevue", "x_date_bae"])
    if {d["x_name"]: d["x_etat"] for d in dossiers} != ETATS or len(dossiers) != len(ETATS):
        return False, "Un dossier a été créé, supprimé ou a changé d'état : il fallait seulement consulter."
    dates = {d["x_name"]: (d["x_date_arrivee_prevue"], d["x_date_bae"]) for d in dossiers}
    if dates["IMP-2026-044"] != ("2026-12-22", False) or dates["IMP-2026-046"] != ("2026-12-10", False):
        return False, "Une date a été modifiée sur un dossier : remettez la valeur d'origine."
    return True, "Les dossiers n'ont pas été modifiés."


def garde_lignes(ctx):
    champs = ["x_date_dechargement", "x_date_sortie", "x_date_retour", "x_jours_franchise"]
    conteneurs = ctx.odoo.search_read("x_conteneur", [], ["x_name", *champs])
    lus = {c["x_name"]: tuple(c[n] for n in champs) for c in conteneurs}
    if lus != CONTENEURS:
        return False, "Un conteneur a été ajouté, supprimé ou modifié : remettez les valeurs d'origine."
    documents = [d["x_etat"] for d in ctx.odoo.search_read("x_document", [], ["x_etat"])]
    if sorted(documents) != ["attendu"] * 3 + ["corriger"] + ["recu"] * 18:
        return False, "Un document a changé d'état : vous deviez seulement constater."
    return True, "Conteneurs et documents intacts."


CHECKS = [
    ("papeterie", "Réponse à M. Tanoh", reponse_papeterie),
    ("froid", "Réponse à Mme Doumbia", reponse_froid),
    ("meubles", "Réponse à M. Lobé", reponse_meubles),
    ("garde-dossiers", "Dossiers non modifiés", garde_dossiers),
    ("garde-lignes", "Conteneurs et documents intacts", garde_lignes),
]
