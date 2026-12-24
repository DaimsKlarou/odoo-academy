"""Correcteur du lab donnees-int-1 (exécuté par l'API, hors du lab).

Le correcteur observe le résultat, pas le code. Il relit les factures par l'API, refait le calcul de son côté et compare
avec le rapport `analyse.vente` et avec le fichier produit par le bouton « Exporter ». Il crée aussi sa propre facture
en mars 2027 et en change la quantité à chaque correction : des valeurs écrites en dur échouent.

Pièges du jeu de données (seed.py) : brouillons et factures annulées, avoirs dont quelques-uns en brouillon, quinze
factures reprises en double, commandes livrées en deux fois (même référence, montant différent), ventes identiques
sans référence, brouillon plus ancien que la vraie facture, clients en euros, ventes par carton de 12, remises,
transport sans article, famille dont le nom contient un point-virgule.
"""

import base64
import csv
import io
from collections import defaultdict

from app.labs.odoo_client import OdooError

MODULE = "analyse_ventes"
DU, AU = "2024-01-01", "2025-12-31"
ESSAI = "ESSAI-CORRECTEUR"
ENTETE = ["mois", "famille", "quantite", "brut", "remise", "net"]
# Factures et avoirs du départ (hors facture du correcteur) : (type, état) -> (nombre, total hors taxes en FCFA).
DEPART = {
    ("out_invoice", "posted"): (365, 122_885_299),
    ("out_invoice", "draft"): (12, 4_629_388),
    ("out_invoice", "cancel"): (13, 3_658_199),
    ("out_refund", "posted"): (23, -1_271_617),
    ("out_refund", "draft"): (2, -15_750),
}


class _Echec(Exception):
    """Une réponse claire pour l'apprenant, pas un incident du correcteur."""


def _fr(valeur):
    return f"{valeur:,.0f}".replace(",", " ")


def _attendu(ctx, debut=DU, fin=AU):
    """Lignes de vente attendues : {id de ligne: dictionnaire}, et les factures écartées par motif."""
    odoo = ctx.odoo
    pieces = odoo.search_read(
        "account.move",
        [
            ("move_type", "in", ["out_invoice", "out_refund"]),
            ("invoice_date", ">=", debut),
            ("invoice_date", "<=", fin),
        ],
        ["move_type", "state", "ref", "commercial_partner_id", "invoice_date", "amount_total", "currency_id",
         "invoice_currency_rate"],
        order="id",
    )  # fmt: skip
    vues, gardees, ecartees = set(), {}, {}
    for p in pieces:
        if p["state"] != "posted":
            ecartees[p["id"]] = "etat"
            continue
        cle = (p["move_type"], p["commercial_partner_id"][0], p["ref"], p["invoice_date"], p["currency_id"][0],
               round(p["amount_total"], 2))  # fmt: skip
        if p["ref"] and cle in vues:
            ecartees[p["id"]] = "doublon"
            continue
        vues.add(cle)
        gardees[p["id"]] = p
    articles = {
        a["id"]: a
        for a in odoo.search_read("product.product", [], ["categ_id", "uom_id"], context={"active_test": False})
    }
    facteurs = {
        u["id"]: u["factor"] for u in odoo.search_read("uom.uom", [], ["factor"], context={"active_test": False})
    }
    lignes = {}
    for ligne in odoo.search_read(
        "account.move.line",
        [("move_id", "in", list(gardees)), ("display_type", "=", "product")],
        ["move_id", "product_id", "product_uom_id", "quantity", "price_unit", "balance"],
    ):
        piece = gardees[ligne["move_id"][0]]
        signe = -1 if piece["move_type"] == "out_refund" else 1
        article = articles[ligne["product_id"][0]] if ligne["product_id"] else None
        facteur = facteurs[ligne["product_uom_id"][0]] / facteurs[article["uom_id"][0]] if article else 1
        brut = signe * ligne["quantity"] * ligne["price_unit"] / (piece["invoice_currency_rate"] or 1)
        lignes[ligne["id"]] = {
            "piece": piece["id"],
            "type": piece["move_type"],
            "euros": abs((piece["invoice_currency_rate"] or 1) - 1) > 1e-6,
            "carton": facteur != 1,
            "article": bool(article),
            "mois": piece["invoice_date"][:7],
            "famille": article["categ_id"][1].split(" / ")[-1] if article and article["categ_id"] else "Sans famille",
            "quantite": signe * ligne["quantity"] * facteur,
            "brut": brut,
            "net": -ligne["balance"],
            "remise": brut + ligne["balance"],
        }
    return lignes, gardees, ecartees


def _rapport(ctx, debut=DU, fin=AU):
    """Lignes du rapport de l'apprenant, regroupées par facture : {facture: {quantite, brut, remise, net}}."""
    etat = ctx.odoo.search_read("ir.module.module", [("name", "=", MODULE)], ["state"])
    if not etat or etat[0]["state"] != "installed":
        raise _Echec("Le module n'est pas installé : cliquez sur « Appliquer ».")
    rows = ctx.odoo.search_read(
        "analyse.vente",
        [("date_facture", ">=", debut), ("date_facture", "<=", fin)],
        ["facture_id", "quantite", "montant_brut", "remise", "montant_net"],
    )
    if not rows:
        raise _Echec(f"Le rapport ne contient aucune ligne du {debut} au {fin}.")
    if len({r["id"] for r in rows}) != len(rows):
        raise _Echec("Des lignes du rapport portent le même identifiant : une jointure multiplie-t-elle les lignes ?")
    trouve = defaultdict(lambda: dict.fromkeys(("quantite", "brut", "remise", "net"), 0.0))
    for r in rows:
        total = trouve[r["facture_id"][0]]
        for champ, source in (
            ("quantite", "quantite"),
            ("brut", "montant_brut"),
            ("remise", "remise"),
            ("net", "montant_net"),
        ):
            total[champ] += r[source]
    return dict(trouve)


def _par_piece(lignes):
    total = defaultdict(lambda: dict.fromkeys(("quantite", "brut", "remise", "net"), 0.0))
    for ligne in lignes.values():
        for champ in ("quantite", "brut", "remise", "net"):
            total[ligne["piece"]][champ] += ligne[champ]
    return total


def _nom(ctx, piece_id):
    return ctx.odoo.call("account.move", "read", ids=[piece_id], fields=["display_name"])[0]["display_name"]


def _controle(fonction):
    """Transforme un échec prévu (ou un refus d'Odoo) en réponse lisible."""

    def lance(ctx):
        try:
            return fonction(ctx)
        except _Echec as exc:
            return False, str(exc)
        except OdooError as exc:
            return False, f"Odoo a répondu une erreur : {exc.message[:200]}"

    return lance


@_controle
def factures_retenues(ctx):
    trouve = _rapport(ctx)
    _, gardees, ecartees = _attendu(ctx)
    en_trop = [p for p in trouve if ecartees.get(p) == "etat"]
    if en_trop:
        return False, f"{len(en_trop)} facture(s) en brouillon ou annulée(s) sont comptées."
    avoirs = {i for i, p in gardees.items() if p["move_type"] == "out_refund"}
    if avoirs - set(trouve):
        return False, f"{len(avoirs - set(trouve))} avoir(s) comptabilisé(s) manquent dans le rapport."
    if set(trouve) - set(gardees) - set(ecartees):
        return False, "Le rapport contient des pièces qui ne sont ni des factures clients ni des avoirs clients."
    return True, "Seules les factures et les avoirs comptabilisés sont lus."


@_controle
def doublons(ctx):
    trouve = _rapport(ctx)
    _, gardees, ecartees = _attendu(ctx)
    restants = [p for p in trouve if ecartees.get(p) == "doublon"]
    if restants:
        return False, f"{len(restants)} facture(s) comptée(s) deux fois, par exemple {_nom(ctx, restants[0])}."
    perdues = [i for i in gardees if i not in trouve and gardees[i]["move_type"] == "out_invoice"]
    if perdues:
        piece = gardees[perdues[0]]
        motif = "référence partagée" if piece["ref"] else "facture sans référence"
        return False, f"{len(perdues)} vraie(s) facture(s) écartée(s), par exemple {_nom(ctx, perdues[0])} ({motif})."
    return True, "Chaque double est écarté, et aucune vraie facture n'est perdue."


@_controle
def montants(ctx):
    trouve = _rapport(ctx)
    lignes, gardees, _ = _attendu(ctx)
    attendu = _par_piece(lignes)
    euros = {x["piece"] for x in lignes.values() if x["euros"]}
    transport = {x["piece"] for x in lignes.values() if not x["article"]}
    for piece, total in attendu.items():
        lu = trouve.get(piece)
        if lu is None:
            return False, "Des factures manquent dans le rapport : voyez d'abord les deux premiers contrôles."
        # En euros, Odoo arrondit la ligne au centime puis au franc : jusqu'à 3,3 FCFA de différence par ligne.
        marge = 12 if piece in euros else 2
        for champ, tolerance in (("net", marge), ("brut", max(marge, 5)), ("remise", max(marge, 5))):
            if abs(lu[champ] - total[champ]) <= tolerance:
                continue
            if gardees[piece]["move_type"] == "out_refund" and lu[champ] * total[champ] < 0:
                return False, "Un avoir augmente les ventes au lieu de les diminuer."
            if piece in transport and lu[champ] < total[champ] and piece not in euros:
                return False, f"{_nom(ctx, piece)} : le transport, facturé sans article, manque dans le {champ}."
            if piece in euros:
                return False, f"{_nom(ctx, piece)} est en euros : son montant ({champ}) n'est pas exact en FCFA."
            return False, f"{_nom(ctx, piece)} : {champ} de {_fr(lu[champ])} FCFA, ce n'est pas exact."
    return True, "Brut, remise et net sont exacts, en FCFA."


@_controle
def quantites(ctx):
    trouve = _rapport(ctx)
    lignes, gardees, _ = _attendu(ctx)
    cartons = {x["piece"] for x in lignes.values() if x["carton"]}
    for piece, total in _par_piece(lignes).items():
        if piece not in trouve:
            return False, "Des factures manquent dans le rapport : voyez d'abord les deux premiers contrôles."
        lu = trouve[piece]["quantite"]
        if abs(lu - total["quantite"]) > 0.01:
            if gardees[piece]["move_type"] == "out_refund" and lu > 0:
                return False, "La quantité d'un avoir doit être négative."
            if piece in cartons:
                return False, f"{_nom(ctx, piece)} contient une vente par carton : la quantité n'est pas en unités."
            return False, f"{_nom(ctx, piece)} : quantité de {lu:g}, ce n'est pas exact."
    return True, "Les quantités sont en unités, cartons compris."


def _export(ctx, nom, debut, fin):
    """Crée (ou réutilise) l'export du correcteur, clique sur « Exporter » et rend le texte du fichier."""
    exports = ctx.odoo.search_read("analyse.export", [("name", "=", nom)], ["id"])
    if exports:
        ident = exports[0]["id"]
    else:
        valeurs = {"name": nom, "date_debut": debut, "date_fin": fin}
        ident = ctx.odoo.call("analyse.export", "create", vals_list=[valeurs])[0]
    ctx.odoo.call("analyse.export", "action_exporter", ids=[ident])
    contenu = ctx.odoo.call("analyse.export", "read", ids=[ident], fields=["fichier"])[0]["fichier"]
    if not contenu:
        raise _Echec("Le bouton « Exporter » ne produit aucun fichier.")
    try:
        return base64.b64decode(contenu).decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise _Echec("Le fichier n'est pas en UTF-8.") from exc


def _nombre(texte, colonne):
    try:
        return float(texte)
    except ValueError as exc:
        raise _Echec(f"« {texte[:20]} » dans la colonne {colonne} : un programme ne sait pas lire ce nombre.") from exc


@_controle
def fichier(ctx):
    _rapport(ctx)
    lignes, _, _ = _attendu(ctx)
    texte = _export(ctx, "Contrôle 2024-2025", DU, AU)
    rows = [r for r in csv.reader(io.StringIO(texte), delimiter=";") if r]
    if not rows or rows[0] != ENTETE:
        return False, "L'en-tête du fichier n'est pas celui demandé."
    if len(rows) == 1:
        return False, "Le fichier ne contient que l'en-tête."
    if any(len(r) != len(ENTETE) for r in rows):
        return False, "Une ligne n'a pas six colonnes : que se passe-t-il quand un nom contient le séparateur ?"
    attendu = defaultdict(lambda: [0.0] * 4)
    for x in lignes.values():
        for i, champ in enumerate(ENTETE[2:]):
            attendu[x["mois"], x["famille"]][i] += x[champ]
    trouve = {}
    for mois, famille, *valeurs in rows[1:]:
        cle = (mois, famille.strip())
        if cle in trouve:
            return False, f"Deux lignes pour {famille} en {mois} : il en faut une seule."
        trouve[cle] = [_nombre(v, c) for v, c in zip(valeurs, ENTETE[2:], strict=True)]
    if set(trouve) != set(attendu):
        ecart = sorted(set(trouve) ^ set(attendu))[0]
        sens = "en trop" if ecart in trouve else "absente"
        return False, f"Ligne {sens} dans le fichier : {ecart[0]}, {ecart[1]}."
    for cle, valeurs in attendu.items():
        for colonne, voulu, lu in zip(ENTETE[2:], valeurs, trouve[cle], strict=True):
            if abs(voulu - lu) > (0.01 if colonne == "quantite" else 10):
                return False, f"{cle[1]}, {cle[0]} : la colonne {colonne} vaut {_fr(lu)}, ce n'est pas exact."
            if colonne != "quantite" and lu != int(lu):
                return False, f"{cle[1]}, {cle[0]} : la colonne {colonne} n'est pas arrondie au franc."
    return True, f"{len(trouve)} lignes exactes, relues par un programme."


@_controle
def suivi(ctx):
    """La facture du correcteur : 3 ou 5 cartons à 24 000 FCFA, remise de 10 %."""
    odoo = ctx.odoo
    _rapport(ctx)
    pieces = odoo.search_read("account.move", [("ref", "=", ESSAI)], ["state", "invoice_line_ids"])
    if pieces:
        piece = pieces[0]["id"]
        ligne = odoo.search_read(
            "account.move.line", [("move_id", "=", piece), ("display_type", "=", "product")], ["quantity"]
        )[0]
        cartons = 5 if ligne["quantity"] == 3 else 3
        if pieces[0]["state"] == "posted":
            odoo.call("account.move", "button_draft", ids=[piece])
        odoo.call(
            "account.move", "write", ids=[piece], vals={"invoice_line_ids": [[1, ligne["id"], {"quantity": cartons}]]}
        )
    else:
        cartons = 3
        carton = odoo.search_read("uom.uom", [("name", "=", "Carton de 12")], ["id"])[0]["id"]
        article = odoo.search_read("product.product", [("default_code", "=", "THE-13")], ["id"])[0]["id"]
        client = odoo.search_read("res.partner", [("customer_rank", ">", 0)], ["id"], limit=1, order="id")[0]["id"]
        ligne = {"product_id": article, "product_uom_id": carton, "quantity": 3, "price_unit": 24000, "discount": 10}
        valeurs = {
            "move_type": "out_invoice",
            "partner_id": client,
            "invoice_date": "2027-03-10",
            "ref": ESSAI,
            "invoice_line_ids": [[0, 0, {**ligne, "tax_ids": [[5, 0, 0]]}]],
        }
        piece = odoo.call("account.move", "create", vals_list=[valeurs])[0]
    odoo.call("account.move", "action_post", ids=[piece])
    lu = _rapport(ctx, "2027-03-01", "2027-03-31").get(piece)
    if lu is None:
        return False, "La facture créée par le correcteur en mars 2027 n'est pas dans le rapport."
    voulu = {"quantite": 12 * cartons, "brut": 24000 * cartons, "remise": 2400 * cartons, "net": 21600 * cartons}
    for champ, valeur in voulu.items():
        if abs(lu[champ] - valeur) > 1:
            return False, f"Facture du correcteur : {champ} de {_fr(lu[champ])} au lieu de {_fr(valeur)}."
    rows = [
        r
        for r in csv.reader(io.StringIO(_export(ctx, "Contrôle mars 2027", "2027-03-01", "2027-03-31")), delimiter=";")
        if r
    ]
    voulue = ["2027-03", "Coffrets ; cadeaux", *(voulu[c] for c in ENTETE[2:])]
    if len(rows) != 2 or len(rows[1]) != 6 or rows[1][:2] != voulue[:2]:
        return False, "Le fichier de mars 2027 doit contenir l'en-tête et une seule ligne, celle du correcteur."
    if any(abs(_nombre(v, c) - w) > 1 for v, c, w in zip(rows[1][2:], ENTETE[2:], voulue[2:], strict=True)):
        return False, "Le fichier de mars 2027 n'a pas suivi la facture du correcteur."
    return True, "Le rapport et le fichier suivent les factures."


@_controle
def factures_intactes(ctx):
    rows = ctx.odoo.search_read(
        "account.move",
        [("move_type", "in", ["out_invoice", "out_refund"]), ("invoice_date", "<", "2027-01-01")],
        ["move_type", "state", "amount_untaxed_signed"],
    )
    trouve = defaultdict(lambda: [0, 0.0])
    for r in rows:
        trouve[r["move_type"], r["state"]][0] += 1
        trouve[r["move_type"], r["state"]][1] += r["amount_untaxed_signed"]
    if set(trouve) != set(DEPART) or any(
        trouve[cle][0] != nombre or abs(trouve[cle][1] - total) > 1 for cle, (nombre, total) in DEPART.items()
    ):
        return (
            False,
            "Une facture a été créée, modifiée ou supprimée : le rapport lit les factures, il ne les corrige pas.",
        )
    return True, "Les factures sont intactes."


CHECKS = [
    ("factures", "Factures et avoirs comptabilisés", factures_retenues),
    ("doublons", "Factures en double écartées", doublons),
    ("montants", "Brut, remise et net en FCFA", montants),
    ("quantites", "Quantités en unités", quantites),
    ("fichier", "Fichier pour l'analyste", fichier),
    ("suivi", "Le rapport suit les nouvelles factures", suivi),
    ("garde-factures", "Factures inchangées", factures_intactes),
]
