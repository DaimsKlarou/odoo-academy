"""Correcteur du lab donnees-deb-1 (exécuté par l'API, hors du lab).

Ventes confirmées de novembre 2026 : 54 000 000 FCFA HT. Marge lue dans Odoo 6 480 000 (12 %), marge réelle 4 860 000
(9 %). Écart : 1 620 000 FCFA, soit 100 ventilateurs x (18 000 - 1 800). Preuve : facture fournisseur ISD-7743.
"""

import html
import re

ARTICLE = "CLI-045"
FACTURE = "ISD-7743"
COUTS = {
    "FRO-200": 150000, "CLI-010": 195000, "TEL-043": 146000, "FRO-300": 240000, "CUI-004": 123000, "LAV-007": 180000,
    "TEL-901": 6000, "CUI-015": 15500, "LAV-101": 12500, "CUI-020": 41000, "CUI-017": 7645, "CLI-045": 1800,
}


def _contient(texte, nombre):
    """Vrai si le nombre figure dans le texte, avec ou sans séparateur de milliers (espace, point, virgule)."""
    chiffres = f"{nombre:,}".split(",")
    motif = r"[\s.,]?".join(chiffres)
    return re.search(rf"(?<!\d){motif}(?!\d)(?![\s.,]\d{{3}}(?!\d))", texte) is not None


def _article(ctx):
    rows = ctx.odoo.search_read(
        "product.product",
        [("default_code", "=", ARTICLE), ("active", "in", [True, False])],
        ["product_tmpl_id", "standard_price"],
    )
    return rows[0]


def _domaine_fiche(ctx):
    """La note ou l'activité peut être sur l'article ou sur sa variante : c'est la même fiche pour l'apprenant."""
    article = _article(ctx)
    return [
        "|",
        "&", ("model", "=", "product.template"), ("res_id", "=", article["product_tmpl_id"][0]),
        "&", ("model", "=", "product.product"), ("res_id", "=", article["id"]),
    ]  # fmt: skip


def _notes(ctx):
    rows = ctx.odoo.search_read(
        "mail.message", _domaine_fiche(ctx) + [("message_type", "=", "comment")], ["body"], order="id"
    )
    texte = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", r["body"] or "")) for r in rows)
    return re.sub(r"\s+", " ", texte).strip()


def note_valeurs(ctx):
    texte = _notes(ctx)
    if not texte:
        return False, "Aucune note sur la fiche de l'article en cause. Comparez la marge article par article."
    if not _contient(texte, 1800):
        return False, "La note ne cite pas la valeur fausse, telle qu'elle est enregistrée dans Odoo."
    if not _contient(texte, 18000):
        return False, "La note ne donne pas la valeur juste, lue sur la facture du fournisseur."
    return True, "La note donne la valeur fausse et la valeur juste."


def note_preuve(ctx):
    texte = _notes(ctx).lower()
    if not texte:
        return False, "Sans note sur la bonne fiche, il n'y a pas encore de preuve."
    pieces = ctx.odoo.search_read(
        "account.move", [("ref", "=", FACTURE), ("move_type", "=", "in_invoice")], ["name", "ref"]
    )
    references = [FACTURE, *(p["name"] for p in pieces if p["name"])]
    if not any(r.lower() in texte for r in references):
        return False, "La note ne cite pas la facture fournisseur qui prouve la valeur juste (sa référence exacte)."
    return True, "La facture du fournisseur est citée."


def note_ecart(ctx):
    if not _contient(_notes(ctx), 1_620_000):
        return False, "Le montant de l'écart en FCFA est absent ou inexact : écart par pièce x quantité vendue."
    return True, "L'écart de 1 620 000 FCFA est chiffré."


def signalement(ctx):
    article = _article(ctx)
    rows = ctx.odoo.search_read(
        "mail.activity",
        [
            "|",
            "&", ("res_model", "=", "product.template"), ("res_id", "=", article["product_tmpl_id"][0]),
            "&", ("res_model", "=", "product.product"), ("res_id", "=", article["id"]),
        ],
        ["user_id"],
    )  # fmt: skip
    if not rows:
        return False, "Aucune activité ouverte sur la fiche de l'article en cause."
    if not any(r["user_id"] and "Nadège Kipré" in r["user_id"][1] for r in rows):
        return False, "L'activité n'est pas assignée à la personne responsable des fiches des articles."
    return True, "Mme Nadège Kipré a une activité sur la fiche."


def rien_corrige(ctx):
    rows = ctx.odoo.search_read(
        "product.product",
        [("default_code", "in", list(COUTS)), ("active", "in", [True, False])],
        ["default_code", "standard_price"],
    )
    if {r["default_code"]: round(r["standard_price"]) for r in rows} != COUTS:
        return False, "Le coût d'au moins un article a changé : il fallait signaler, pas corriger."
    return True, "Aucun coût n'a été modifié."


def pieces_intactes(ctx):
    commandes = ctx.odoo.search_read(
        "sale.order",
        [("state", "=", "sale"), ("date_order", ">=", "2026-11-01"), ("date_order", "<", "2026-12-01")],
        ["amount_untaxed", "margin"],
    )
    if (
        len(commandes) != 20
        or round(sum(c["amount_untaxed"] for c in commandes)) != 54_000_000
        or round(sum(c["margin"] for c in commandes)) != 6_480_000
    ):
        return False, "Les commandes confirmées de novembre ont été modifiées."
    factures = ctx.odoo.search_count("account.move", [("move_type", "=", "in_invoice"), ("state", "=", "posted")])
    if factures != 3:
        return False, "Les factures des fournisseurs doivent rester telles quelles."
    return True, "Commandes et factures sont intactes."


def pas_de_fausse_alerte(ctx):
    article = _article(ctx)
    total = ctx.odoo.search_count("mail.activity", [("res_model", "in", ["product.template", "product.product"])])
    bonnes = ctx.odoo.search_count(
        "mail.activity",
        [
            "|",
            "&", ("res_model", "=", "product.template"), ("res_id", "=", article["product_tmpl_id"][0]),
            "&", ("res_model", "=", "product.product"), ("res_id", "=", article["id"]),
        ],
    )  # fmt: skip
    if total != bonnes:
        return False, "Un article sain est signalé : une marge forte ou négative n'est pas forcément une erreur."
    return True, "Aucun article sain n'est signalé."


CHECKS = [
    ("valeurs", "Note : valeur fausse et valeur juste", note_valeurs),
    ("preuve", "Note : facture du fournisseur citée", note_preuve),
    ("ecart", "Note : écart chiffré en FCFA", note_ecart),
    ("signalement", "Activité pour la responsable des achats", signalement),
    ("garde-couts", "Aucun coût corrigé", rien_corrige),
    ("garde-pieces", "Commandes et factures intactes", pieces_intactes),
    ("garde-alerte", "Pas de fausse alerte sur un article sain", pas_de_fausse_alerte),
]
