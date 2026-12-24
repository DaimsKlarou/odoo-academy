"""Correcteur du lab pilotage-ava-3 (exécuté par l'API, hors du lab).

Pièges voulus dans les données (avril à septembre 2026, 322 commandes confirmées au départ, 312 justes) :
- 7 commandes saisies deux fois (même référence BC-…), dont 6 au T3, et 3 commandes du client de formation : le CA du T3
  semble monter alors qu'il baisse ;
- 4 tableaux de l'atelier dont le coût a un zéro de trop : ils accusent l'atelier à tort ;
- 12 commandes sans équipe commerciale ;
- fausses pistes réelles mais faibles : moins d'armoires vendues, 4 % de remise sur les installations ;
- trois factures échues au 30/09 et payées en octobre, qu'une liste ouverte aujourd'hui ne montre plus.
Vraie cause : Métaux du Levant augmente les câbles et le cuivre au 1er juillet, sans hausse des prix de vente.
Le style des textes n'est jamais noté.
"""

import html
import re
import unicodedata

REFS = [f"BC-{n}" for n in range(1001, 1313)]
EN_DOUBLE = [f"BC-{n}" for n in (1080, 1165, 1192, 1210, 1236, 1262, 1301)]
EQUIPES = {"CAB": "Négoce", "CUI": "Négoce", "APP": "Négoce", "ECL": "Négoce", "TAB": "Atelier", "SER": "Services"}
COUTS_CUIVRE = {"CAB-25": (33000, 40500), "CAB-60": (88000, 108000), "CUI-10": (60000, 73500)}
MONTANTS = {
    "CA HT T2 2026": 93_317_000,
    "CA HT T3 2026": 88_818_000,
    "Baisse de marge": 9_178_100,
    "Commande médiane T3 2026": 462_000,
    "Surcoût d'achat T3 2026": 7_680_500,
    "Créances échues au 30/09/2026": 11_089_000,
}
TAUX = {
    "Taux de marge T2 2026": (29.0, 0.1),
    "Taux de marge T3 2026": (20.2, 0.1),
    "Part de la baisse expliquée": (83.7, 0.5),
}
GAINS = {"A": 3_670_400, "B": 5_607_500}
PARTIES = ("Question", "Données et limites", "Constats", "Cause", "Recommandation", "Décision demandée")
LIGNES_FICHE = ("Définition", "Formule", "Source", "Fréquence", "Seuil", "Responsable")
RESPONSABLES = {
    "aminata.doukoure": "Aminata Doukouré",
    "firmin.lohourignon": "Firmin Lohourignon",
    "sylvain.tchimou": "Sylvain Tchimou",
    "nathalie.essoh": "Nathalie Essoh",
    "yacouba.sidibe": "Yacouba Sidibé",
}
TOTAL_JUSTE = 182_135_000


# --- Lecture des textes : sans accents ni majuscules, une ligne par paragraphe.


def _simple(texte):
    texte = texte.replace("’", "'").replace("−", "-")
    texte = unicodedata.normalize("NFKD", texte)
    return re.sub(r"[^\S\n]+", " ", "".join(c for c in texte if not unicodedata.combining(c)).lower())


def _lignes(corps):
    texte = re.sub(r"</(p|div|li|h[1-6]|tr|blockquote)>|<br\s*/?>", "\n", corps or "")
    texte = _simple(html.unescape(re.sub(r"<[^>]+>", " ", texte)))
    return [ligne.strip(" -•*\t") for ligne in texte.split("\n") if ligne.strip(" -•*\t")]


def _apres(lignes, libelle):
    """Texte qui suit « libellé : » (dernière occurrence), ou None. Le tableau d'un article est aussi accepté."""
    motif = re.compile(rf"{re.escape(_simple(libelle))}\s*:?\s*(.*)")
    trouve = None
    for i, ligne in enumerate(lignes):
        m = motif.match(ligne) or re.search(rf"\b{re.escape(_simple(libelle))}\s*:\s*(.*)", ligne)
        if m:
            trouve = m[1].strip() or (lignes[i + 1] if i + 1 < len(lignes) else "")
    return trouve


def _montant(texte):
    m = re.match(r"\D{0,20}?(\d{1,3}(?:[ .,]\d{3})+|\d+)", texte or "")
    return int(re.sub(r"\D", "", m[1])) if m else None


def _taux(texte):
    m = re.match(r"\D{0,20}?(\d+(?:[.,]\d+)?)", texte or "")
    return float(m[1].replace(",", ".")) if m else None


def _article(ctx, nom):
    rows = ctx.odoo.search_read("knowledge.article", [("name", "ilike", nom)], ["name", "body"], order="id")
    rows = [r for r in rows if _simple(r["name"]).strip() == _simple(nom)]
    return _lignes(rows[-1]["body"]) if rows else None


def _parties(lignes):
    """Texte de chaque partie : du titre jusqu'au titre suivant."""
    titres = {_simple(p): p for p in PARTIES}
    contenu, courante = {}, None
    for ligne in lignes:
        nue = re.sub(r"^[\divx]+[.)]\s*", "", ligne).rstrip(" :?.")
        if nue in titres:
            courante = titres[nue]
            contenu.setdefault(courante, "")
        elif courante:
            contenu[courante] += " " + ligne
    return contenu


RAPPORT = "Rapport marge T3 2026"
SANS_RAPPORT = f"Aucun article « {RAPPORT} » dans Connaissances."


# --- Données


def _commandes(ctx):
    return ctx.odoo.search_read(
        "sale.order",
        [("state", "=", "sale")],
        ["client_order_ref", "partner_id", "team_id", "amount_untaxed"],
        order="date_order, id",
    )


def commandes_en_trop(ctx):
    rows = _commandes(ctx)
    if any("CLIENT TEST" in r["partner_id"][1] for r in rows):
        return False, "Des commandes de formation comptent encore comme des ventes."
    refs = [r["client_order_ref"] for r in rows]
    restants = sum(refs.count(ref) > 1 for ref in EN_DOUBLE)
    if restants:
        return False, f"{restants} référence(s) client portent encore deux commandes confirmées."
    return True, "Chaque commande confirmée est une vraie vente, comptée une fois."


def _lignes_vente(ctx):
    return ctx.odoo.search_read(
        "sale.order.line",
        [("state", "=", "sale"), ("order_id.client_order_ref", "=like", "BC-%")],
        ["order_id", "product_id", "purchase_price"],
    )


def _code(ligne):
    return re.search(r"\[([A-Z]{3}-[A-Z0-9]{2})\]", ligne["product_id"][1])[1]


def equipes(ctx):
    attendu = {x["order_id"][0]: EQUIPES[_code(x)[:3]] for x in _lignes_vente(ctx)}
    commandes = [r for r in _commandes(ctx) if r["id"] in attendu]
    vides = sum(not r["team_id"] for r in commandes)
    if vides:
        return False, f"{vides} commande(s) confirmée(s) n'ont pas d'équipe commerciale."
    if any(r["team_id"][1] != attendu[r["id"]] for r in commandes):
        return False, "Des commandes sont rattachées à une équipe qui ne vend pas ces articles."
    return True, "Chaque commande est dans la bonne activité."


def couts(ctx):
    tableaux = [x for x in _lignes_vente(ctx) if _code(x) == "TAB-24"]
    faux = sum(round(x["purchase_price"]) != 182_000 for x in tableaux)
    if faux:
        return False, f"{faux} ligne(s) de vente de l'atelier ont un coût différent de la fiche article."
    return True, "Les coûts de l'atelier sont justes."


# --- Rapport


def parties(ctx):
    lignes = _article(ctx, RAPPORT)
    if lignes is None:
        return False, SANS_RAPPORT
    contenu = _parties(lignes)
    absentes = [p for p in PARTIES if p not in contenu]
    if absentes:
        return False, f"Partie(s) absente(s), à mettre en titre : {', '.join(absentes)}."
    courtes = [p for p in PARTIES if len(contenu[p].split()) < 10]
    if courtes:
        return False, f"Partie(s) presque vide(s) : {', '.join(courtes)}."
    return True, "Les six parties sont présentes. Le style n'est pas noté : relisez-vous."


def indicateurs(ctx):
    lignes = _article(ctx, RAPPORT)
    if lignes is None:
        return False, SANS_RAPPORT
    absents, faux = [], []
    for libelle, attendu in MONTANTS.items():
        valeur = _montant(_apres(lignes, libelle))
        if valeur is None:
            absents.append(libelle)
        elif abs(valeur - attendu) > attendu * 0.002:
            faux.append(libelle)
    for libelle, (attendu, tolerance) in TAUX.items():
        valeur = _taux(_apres(lignes, libelle))
        if valeur is None:
            absents.append(libelle)
        elif abs(valeur - attendu) > tolerance + 0.001:
            faux.append(libelle)
    if absents:
        return False, f"Ligne absente ou mal libellée : {', '.join(absents)}."
    if faux:
        return False, f"À recalculer (données corrigées, période, définition) : {', '.join(faux)}."
    return True, "Les neuf indicateurs sont justes."


def cause(ctx):
    lignes = _article(ctx, RAPPORT)
    if lignes is None:
        return False, SANS_RAPPORT
    texte = _parties(lignes).get("Cause", "")
    if "cable" not in texte and "cuivre" not in texte:
        return False, "La partie Cause ne nomme pas la famille d'articles dont la marge a vraiment baissé."
    if "metaux du levant" not in texte:
        return False, "La famille est nommée. Il manque le fournisseur : qui a changé ses prix, et quand ?"
    return True, "La cause est nommée : la famille et le fournisseur."


def recommandation(ctx):
    lignes = _article(ctx, RAPPORT)
    if lignes is None:
        return False, SANS_RAPPORT
    option = re.match(r"(?:l'|option )?\s*([abc])\b", _apres(lignes, "Option retenue") or "")
    if not option:
        return False, "Il manque la ligne « Option retenue : » avec une seule lettre, A, B ou C."
    lettre = option[1].upper()
    if lettre == "C":
        return False, "L'option C ne traite pas la cause : comparez le taux de marge de l'atelier au T2 et au T3."
    gain = _montant(_apres(lignes, "Gain trimestriel attendu"))
    if gain is None:
        return False, "Il manque la ligne « Gain trimestriel attendu : » avec un montant."
    if abs(gain - GAINS[lettre]) > GAINS[lettre] * 0.005:
        return False, f"Le gain annoncé ne correspond pas à l'option {lettre}, à quantités du T3 inchangées."
    return True, f"Option {lettre}, avec un gain cohérent. Au comité de décider."


def fiche(ctx):
    nom = "Fiche indicateur : Taux de marge brute"
    lignes = _article(ctx, nom)
    if lignes is None:
        return False, f"Aucun article « {nom} » dans Connaissances."
    valeurs = {x: _apres(lignes, x) or "" for x in LIGNES_FICHE}
    vides = [x for x, v in valeurs.items() if len(v) < 3]
    if vides:
        return False, f"Ligne(s) absente(s) ou vide(s) dans la fiche : {', '.join(vides)}."
    if not re.search(r"\d", valeurs["Seuil"]):
        return False, "Le seuil doit être un chiffre : à partir de quel taux faut-il réagir ?"
    if not any(_simple(n) in valeurs["Responsable"] for n in RESPONSABLES.values()):
        return False, "Le responsable de l'indicateur doit être l'un des cinq responsables, avec son nom complet."
    return True, "L'indicateur a une définition, une source, un seuil et un responsable."


# --- Plan d'action


def plan(ctx):
    nom = "Plan d'action T4 2026"
    projets = ctx.odoo.search_read("project.project", [("name", "ilike", "T4 2026")], ["name"])
    ids = [p["id"] for p in projets if _simple(p["name"]).strip() == _simple(nom)]
    if not ids:
        return False, f"Aucun projet « {nom} »."
    taches = ctx.odoo.search_read(
        "project.task", [("project_id", "in", ids)], ["name", "user_ids", "date_deadline", "description"]
    )
    if len(taches) < 4:
        return False, f"{len(taches)} tâche(s) dans le plan : il en faut au moins quatre."
    equipe = ctx.odoo.search_read("res.users", [("login", "in", list(RESPONSABLES))], ["login"])
    autorises, vus, textes = {u["id"] for u in equipe}, set(), []
    for tache in taches:
        titre = tache["name"]
        concernes = autorises & set(tache["user_ids"])
        if not concernes:
            return False, f"« {titre} » n'est confiée à aucun des cinq responsables."
        vus |= concernes
        if not "2026-10-01" <= (tache["date_deadline"] or "")[:10] <= "2026-12-31":
            return False, f"« {titre} » n'a pas d'échéance entre le 1er octobre et le 31 décembre 2026."
        lignes = _lignes(tache["description"])
        if len(_apres(lignes, "Cause") or "") < 10:
            return False, f"« {titre} » : la ligne « Cause : » manque ou est vide dans la description."
        if not re.search(r"\d", _apres(lignes, "Indicateur") or ""):
            return False, f"« {titre} » : la ligne « Indicateur : » doit contenir une cible chiffrée."
        textes.append(_simple(titre) + " " + " ".join(lignes))
    if len(vus) < 2:
        return False, "Toutes les tâches reposent sur une seule personne : répartissez-les."
    for sujet, mots in (
        ("la cause principale", r"cable|cuivre"),
        ("la qualité des données", r"donnee|saisie|doublon"),
        ("les créances", r"creance|relance|impaye|recouvrement"),
    ):
        if not any(re.search(mots, t) for t in textes):
            return False, f"Aucune tâche du plan ne traite {sujet}."
    return True, "Chaque action a une cause, un responsable, une échéance et un indicateur."


# --- Ce qu'il ne fallait pas casser


def ventes_intactes(ctx):
    par_ref = {}
    for r in _commandes(ctx):
        par_ref.setdefault(r["client_order_ref"], r["amount_untaxed"])
    manquantes = [ref for ref in REFS if ref not in par_ref]
    if manquantes:
        return False, f"{len(manquantes)} vraie(s) commande(s) ne sont plus confirmées."
    if round(sum(par_ref[ref] for ref in REFS)) != TOTAL_JUSTE:
        return False, "Le montant d'une vraie commande a été modifié."
    for x in _lignes_vente(ctx):
        if _code(x) in COUTS_CUIVRE and round(x["purchase_price"]) not in COUTS_CUIVRE[_code(x)]:
            return False, "Le coût d'une vente de câbles ou de cuivre a été modifié : il était juste."
    return True, "Les 312 vraies commandes sont intactes."


def pieces_intactes(ctx):
    factures = ctx.odoo.search_read(
        "account.move", [("move_type", "=", "out_invoice"), ("state", "=", "posted")], ["amount_untaxed"]
    )
    if len(factures) != 14 or round(sum(f["amount_untaxed"] for f in factures)) != 18_880_000:
        return False, "Une facture client a été ajoutée, modifiée ou annulée."
    devis = ctx.odoo.search_read("purchase.order", [("partner_id.name", "=", "Tréfileries du Golfe")], ["state"])
    if not devis or any(d["state"] not in ("draft", "sent") for d in devis):
        return False, "L'offre du second fournisseur a été confirmée ou annulée : la décision revient au comité."
    if ctx.odoo.search_count("purchase.order", [("state", "=", "purchase")]) != 18:
        return False, "Un achat confirmé a été ajouté ou annulé."
    return True, "Factures et achats inchangés, et le comité reste libre de décider."


CHECKS = [
    ("commandes", "Doublons et essais écartés des ventes", commandes_en_trop),
    ("equipes", "Commandes rattachées à la bonne activité", equipes),
    ("couts", "Coûts de l'atelier corrigés", couts),
    ("parties", "Rapport en six parties", parties),
    ("indicateurs", "Neuf indicateurs justes", indicateurs),
    ("cause", "Cause de la baisse nommée", cause),
    ("recommandation", "Option chiffrée et cohérente", recommandation),
    ("fiche", "Fiche de l'indicateur", fiche),
    ("plan", "Plan d'action complet", plan),
    ("garde-ventes", "Vraies commandes intactes", ventes_intactes),
    ("garde-pieces", "Factures et achats inchangés", pieces_intactes),
]
