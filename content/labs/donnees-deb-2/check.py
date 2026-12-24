"""Correcteur du lab donnees-deb-2 (exécuté par l'API, hors du lab).

Chaque favori Q1 à Q5 est rejoué : son domaine et ses regroupements doivent donner le même résultat que la recherche
de référence, quel que soit l'écran choisi. Les périodes sont fixes : aucun contrôle ne dépend de la date du jour.
"""

import ast
import html
import re

NOVEMBRE = ("2026-11-01", "2026-12-01")

# Écran (modèle) : mesure en FCFA hors taxes ou montant dû, puis champ de chaque regroupement demandé.
ECRANS = {
    "sale.report": ("price_subtotal", {
        "client": ("partner_id", "commercial_partner_id"), "famille": ("categ_id",), "mois": ("date",),
        "vendeur": ("user_id",),
    }),
    "sale.order": ("amount_untaxed", {"client": ("partner_id",), "vendeur": ("user_id",)}),
    "sale.order.line": ("price_subtotal", {"client": ("order_partner_id",), "vendeur": ("salesman_id",)}),
    "account.move": ("amount_residual", {"client": ("partner_id", "commercial_partner_id")}),
    "account.move.line": ("amount_residual", {"client": ("partner_id",)}),
    "purchase.report": ("untaxed_total", {"fournisseur": ("partner_id", "commercial_partner_id")}),
    "purchase.order": ("amount_untaxed", {"fournisseur": ("partner_id",)}),
    "purchase.order.line": ("price_subtotal", {"fournisseur": ("partner_id",)}),
}  # fmt: skip

REFERENCES = {
    "Q1": ("sale.report", [("state", "=", "sale"), ("date", ">=", NOVEMBRE[0]), ("date", "<", NOVEMBRE[1])],
           ("client",)),
    "Q2": ("sale.report", [("state", "=", "sale"), ("date", ">=", "2026-09-01"), ("date", "<", NOVEMBRE[1])],
           ("famille", "mois")),
    "Q3": ("account.move", [("move_type", "=", "out_invoice"), ("state", "=", "posted"), ("amount_residual", ">", 0),
                            ("invoice_date_due", "<=", "2026-11-30")], ("client",)),
    "Q4": ("sale.order", [("state", "=", "sent"), ("date_order", ">=", "2026-10-01"),
                          ("date_order", "<", NOVEMBRE[0])], ("vendeur",)),
    "Q5": ("purchase.order", [("state", "=", "purchase"), ("date_approve", ">=", NOVEMBRE[0]),
                              ("date_approve", "<", NOVEMBRE[1])], ("fournisseur",)),
}  # fmt: skip


def _totaux(ctx, modele, domaine, axes):
    """Montants par groupe : {(clé du groupe, ...): montant}, sans les groupes à zéro."""
    mesure, champs = ECRANS[modele]
    groupes = [champs[axe][0] + (":month" if axe == "mois" else "") for axe in axes]
    rows = ctx.odoo.call(
        modele, "formatted_read_group", domain=domaine, groupby=groupes, aggregates=[f"{mesure}:sum"]
    )
    resultat = {}
    for row in rows:
        cle = tuple(row[g][0] if isinstance(row[g], list) else row[g] for g in groupes)
        montant = round(row[f"{mesure}:sum"] or 0)
        if montant:
            resultat[cle] = montant
    return resultat


def _reference(ctx, question):
    modele, domaine, axes = REFERENCES[question]
    return _totaux(ctx, modele, domaine, axes)


def _litteral(texte, defaut):
    try:
        return ast.literal_eval(texte or "") or defaut
    except (ValueError, SyntaxError):
        return None


def _regroupements(contexte):
    """Champs regroupés par le favori, dans une liste, un tableau croisé ou un graphique."""
    noms = []
    for cle in ("group_by", "pivot_row_groupby", "pivot_column_groupby", "graph_groupbys"):
        valeur = contexte.get(cle) or []
        noms += [valeur] if isinstance(valeur, str) else list(valeur)
    return noms


def _domaine_ecran(ctx, favori):
    """Filtre fixe de l'écran où le favori a été enregistré (il s'ajoute toujours au favori)."""
    if not favori["action_id"]:
        return []
    action = favori["action_id"][0] if isinstance(favori["action_id"], list) else favori["action_id"]
    rows = ctx.odoo.search_read("ir.actions.act_window", [("id", "=", action)], ["domain"])
    return list(_litteral(rows[0]["domain"], []) or []) if rows else []


def _juger(ctx, question, favori):
    _, _, axes = REFERENCES[question]
    modele = favori["model_id"]
    if modele not in ECRANS or any(axe not in ECRANS[modele][1] for axe in axes):
        return False, f"{question} : cet écran ne permet pas de répondre à la question telle qu'elle est posée."
    domaine, contexte = _litteral(favori["domain"], []), _litteral(favori["context"], {})
    if domaine is None or contexte is None:
        return False, f"{question} : la période du favori dépend du jour où on l'ouvre. Choisissez une période fixe."
    regroupes = _regroupements(contexte)
    for axe in axes:
        champs = ECRANS[modele][1][axe]
        trouves = [r for r in regroupes if r.split(":")[0] in champs]
        if axe == "mois":
            trouves = [r for r in trouves if r.split(":")[-1] in ("month", *champs)]
        if not trouves:
            return False, f"{question} : le favori n'est pas regroupé par {axe}."
    domaine = [tuple(x) if isinstance(x, list) else x for x in domaine]
    if _totaux(ctx, modele, _domaine_ecran(ctx, favori) + domaine, axes) != _reference(ctx, question):
        return False, f"{question} : le résultat n'est pas le bon. Relisez la définition : statut, période, pièce."
    if favori["user_ids"]:
        return False, f"{question} : le favori est juste, mais il n'est pas partagé avec toute l'équipe."
    return True, f"{question} : bon résultat, bien regroupé et partagé."


def favori(question):
    def verifier(ctx):
        rows = ctx.odoo.search_read(
            "ir.filters",
            [("name", "=ilike", f"{question}%")],
            ["name", "model_id", "domain", "context", "user_ids", "action_id"],
            order="id",
        )
        if not rows:
            return False, f"Aucun favori dont le nom commence par {question}."
        verdicts = [_juger(ctx, question, row) for row in rows]
        return next((v for v in verdicts if v[0]), verdicts[-1])

    return verifier


def _contient(texte, nombre):
    """Vrai si le nombre figure dans le texte, avec ou sans séparateur de milliers (espace, point, virgule)."""
    motif = r"[\s.,]?".join(f"{nombre:,}".split(","))
    return re.search(rf"(?<!\d){motif}(?!\d)(?![\s.,]\d{{3}}(?!\d))", texte) is not None


def _premier(ctx, question, modele):
    """Nom et montant du premier groupe (client ou famille), tous mois confondus."""
    cumul = {}
    for cle, montant in _reference(ctx, question).items():
        cumul[cle[0]] = cumul.get(cle[0], 0) + montant
    meilleur = max(cumul, key=cumul.get)
    [row] = ctx.odoo.search_read(modele, [("id", "=", meilleur)], ["name"])
    return row["name"], cumul[meilleur]


def note(ctx):
    directeur = ctx.odoo.search_read("res.partner", [("name", "=", "Olivier Séry")], ["id"])
    if not directeur:
        return False, "La fiche contact du directeur est introuvable."
    rows = ctx.odoo.search_read(
        "mail.message",
        [("model", "=", "res.partner"), ("res_id", "=", directeur[0]["id"]), ("message_type", "=", "comment")],
        ["body"],
        order="id",
    )
    texte = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", r["body"] or "")) for r in rows)
    texte = re.sub(r"\s+", " ", texte)
    if not texte.strip():
        return False, "Aucune note sur la fiche contact de M. Olivier Séry."
    client, montant_client = _premier(ctx, "Q1", "res.partner")
    famille, montant_famille = _premier(ctx, "Q2", "product.category")
    attendus = {
        "Q1": (client, montant_client),
        "Q2": (famille, montant_famille),
        **{q: ("", sum(_reference(ctx, q).values())) for q in ("Q3", "Q4", "Q5")},
    }
    faux = [q for q, (nom, m) in attendus.items() if nom.lower() not in texte.lower() or not _contient(texte, m)]
    if faux:
        return False, f"Réponse absente ou inexacte dans la note : {', '.join(faux)}."
    return True, "Les cinq réponses sont dans la note, avec les bons montants."


def documents_intacts(ctx):
    for modele, champ, domaine, nombre, total in DOCUMENTS:
        rows = ctx.odoo.search_read(modele, domaine, [champ])
        if len(rows) != nombre or round(sum(r[champ] for r in rows)) != total:
            return False, "Une commande, un devis ou une facture a été modifié : il fallait seulement lire."
    return True, "Aucun document n'a été modifié."


# Nombre et montant des documents livrés avec le lab.
DOCUMENTS = [
    ("sale.order", "amount_untaxed", [("state", "=", "sale")], 67, 46_530_000),
    ("sale.order", "amount_untaxed", [("state", "!=", "sale")], 26, 16_887_600),
    ("purchase.order", "amount_untaxed", [], 17, 35_227_680),
    ("account.move", "amount_total", [("move_type", "in", ["out_invoice", "out_refund"])], 10, 3_522_300),
]

CHECKS = [
    ("q1", "Q1 : commandes de novembre par client", favori("Q1")),
    ("q2", "Q2 : ventes par famille et par mois", favori("Q2")),
    ("q3", "Q3 : factures échues au 30 novembre", favori("Q3")),
    ("q4", "Q4 : devis d'octobre sans réponse", favori("Q4")),
    ("q5", "Q5 : achats de novembre par fournisseur", favori("Q5")),
    ("note", "Réponses chiffrées au directeur", note),
    ("garde-documents", "Aucun document modifié", documents_intacts),
]
