"""Correcteur du lab assurance-ava-1 (exécuté par l'API, hors du lab).

Le correcteur observe le résultat, pas le code. Un reçu et une ligne de journal ne se suppriment pas : chaque contrôle
travaille donc dans une année vierge, à partir de 2031, avec ses propres contrats « CTRL », et y laisse ses traces.
Les encaissements passent par Mireille, avec ses droits réels.

Unicité « par la base » : on crée dans le même appel une ligne en double ET une ligne impossible. L'appel échoue
toujours et ne laisse rien ; si le message change à cause du double, c'est que la base l'a refusé. Quand les droits
empêchent déjà la création, on lit la contrainte déclarée.
"""

import calendar
import re

from app.labs.odoo_client import OdooError

MODULE = "primes_recurrentes"
MIREILLE = "mireille.caisse"
CONTRATS = {
    "TAM-2027-001": (12_500, "1", "2027-01-31", "2027-12-31", "vigueur"),
    "TAM-2027-002": (48_000, "3", "2027-02-15", "2027-12-31", "vigueur"),
    "TAM-2027-003": (9_000, "1", "2027-01-05", "2027-12-31", "suspendu"),
}
ABSENT = 999_999_999


class _Echec(Exception):
    """Une réponse claire pour l'apprenant, pas un incident du correcteur."""


def _installe(ctx):
    rows = ctx.odoo.search_read("ir.module.module", [("name", "=", MODULE)], ["state"])
    return bool(rows) and rows[0]["state"] == "installed"


def _nettoie(ctx):
    """Retire les échéances en double sans reçu : elles empêcheraient la contrainte d'unicité de s'installer."""
    try:
        vues, copies = set(), []
        lignes = ctx.odoo.search_read("prime.echeance", [], ["contrat_id", "date_echeance", "recu_ids"])
        for ligne in sorted(lignes, key=lambda e: (not e["recu_ids"], e["id"])):
            cle = (ligne["contrat_id"][0], ligne["date_echeance"])
            if cle in vues and not ligne["recu_ids"]:
                copies.append(ligne["id"])
            vues.add(cle)
        if copies:
            ctx.odoo.call("prime.echeance", "unlink", ids=copies)
    except OdooError:
        return  # module incomplet ou suppression interdite : le contrôle le dira


def _controle(fonction):
    """Transforme un échec prévu (ou un refus d'Odoo) en réponse lisible."""

    def lance(ctx):
        if not _installe(ctx):
            return False, "Le module n'est pas installé : cliquez sur « Appliquer »."
        try:
            return fonction(ctx)
        except _Echec as exc:
            return False, str(exc)
        except OdooError as exc:
            return False, f"Odoo a répondu une erreur : {exc.message[:200]}"
        finally:
            _nettoie(ctx)

    return lance


def _annee(ctx):
    """Première année, à partir de 2031, sans reçu ni contrat du correcteur."""
    annees = [2030]
    for modele, champ in (("prime.recu", "date_paiement"), ("prime.contrat", "date_fin")):
        lignes = ctx.odoo.search_read(modele, [(champ, "!=", False)], [champ], order=f"{champ} desc", limit=1)
        annees += [int(ligne[champ][:4]) for ligne in lignes]
    return max(annees) + 1


def _contrat(ctx, debut, fin, montant=10_000, periodicite="1", etat="vigueur"):
    valeurs = {
        "name": f"CTRL {debut}",
        "montant_prime": montant,
        "periodicite": periodicite,
        "date_debut": debut,
        "date_fin": fin,
        "etat": etat,
    }
    return ctx.odoo.call("prime.contrat", "create", vals_list=[valeurs])[0]


def _genere(ctx, limite):
    ctx.odoo.call("prime.echeance", "generer", date_limite=limite)


def _echeances(ctx, contrat):
    champs = ["date_echeance", "montant", "etat"]
    return ctx.odoo.search_read("prime.echeance", [("contrat_id", "=", contrat)], champs, order="date_echeance, id")


def _dues(ctx, an, nombre=3, montant=10_000):
    """Un contrat mensuel de l'année `an` et ses `nombre` premières échéances."""
    contrat = _contrat(ctx, f"{an}-01-10", f"{an}-12-31", montant=montant)
    _genere(ctx, f"{an}-{nombre:02d}-28")
    lignes = _echeances(ctx, contrat)
    if len(lignes) != nombre:
        raise _Echec(f"Contrat mensuel depuis le 10 janvier : {len(lignes)} échéances après {nombre} mois.")
    return contrat, [ligne["id"] for ligne in lignes]


def _encaisse(ctx, echeance, reference, date, montant=10_000, moyen="mobile"):
    try:
        reponse = ctx.as_user(MIREILLE).call(
            "prime.echeance", "encaisser", ids=[echeance],
            montant=montant, reference=reference, moyen=moyen, date_paiement=date,
        )  # fmt: skip
    except OdooError as exc:
        raise _Echec(
            f"« encaisser », appelée par Mireille, a levé une erreur au lieu de répondre : {exc.message[:140]}"
        ) from exc
    if not isinstance(reponse, dict) or not {"accepte", "recu", "motif"} <= set(reponse):
        raise _Echec("« encaisser » doit rendre un dictionnaire avec « accepte », « recu » et « motif ».")
    return reponse


def _recus(ctx, *domaine):
    champs = ["name", "echeance_id", "montant", "reference", "date_paiement"]
    return ctx.odoo.search_read("prime.recu", list(domaine), champs, order="id")


def _journal(ctx, contrat, operation):
    champs = ["detail", "champ", "ancienne_valeur", "nouvelle_valeur", "auteur_id"]
    domaine = [("contrat_id", "=", contrat), ("operation", "=", operation)]
    return ctx.odoo.search_read("prime.journal", domaine, champs, order="id")


def _refuse(client, modele, methode, **kwargs):
    """Vrai si Odoo refuse l'appel."""
    try:
        client.call(modele, methode, **kwargs)
    except OdooError:
        return True
    return False


def _message(ctx, modele, lignes):
    try:
        ctx.odoo.call(modele, "create", vals_list=lignes)
    except OdooError as exc:
        return exc.message
    return ""


def _base_refuse(ctx, modele, double, impossible, colonnes):
    """Le double est-il refusé par la base ? Rien n'est créé : la seconde ligne fait toujours échouer l'appel.

    Si personne n'a le droit de créer à la main (le message est alors le même), on lit la contrainte déclarée.
    """
    if _message(ctx, modele, [double, impossible]) != _message(ctx, modele, [impossible]):
        return True
    declarees = ctx.odoo.search_read(
        "ir.model.constraint", [("model.model", "=", modele), ("type", "!=", "f")], ["definition"]
    )
    for contrainte in declarees:
        trouve = re.search(r"UNIQUE[^(]*\(([^)]*)\)", contrainte["definition"] or "", re.IGNORECASE)
        if trouve and {c.strip(' "') for c in trouve[1].split(",")} == set(colonnes):
            return True
    return False


def _mois(an, jour):
    return [f"{an}-{m:02d}-{min(jour, calendar.monthrange(an, m)[1]):02d}" for m in range(1, 13)]


@_controle
def echeances(ctx):
    an = _annee(ctx)
    fin_mois = _contrat(ctx, f"{an}-01-31", f"{an}-12-31")
    trimestre = _contrat(ctx, f"{an}-02-15", f"{an}-09-30", periodicite="3")
    suspendu = _contrat(ctx, f"{an}-01-05", f"{an}-12-31", etat="suspendu")
    attendu = _mois(an, 31)
    _genere(ctx, attendu[2])
    dates = [e["date_echeance"] for e in _echeances(ctx, fin_mois)]
    if dates[:2] == attendu[:2] and len(dates) == 3 and dates != attendu[:3]:
        return False, f"Contrat du 31 janvier : après février, l'échéance de mars tombe le {dates[2]}, pas le 31."
    if dates != attendu[:3]:
        return False, f"Contrat du 31 janvier, généré jusqu'au 31 mars compris : dates trouvées {', '.join(dates)}."
    if _echeances(ctx, suspendu):
        return False, "Un contrat suspendu a reçu une échéance."
    _genere(ctx, f"{an}-12-31")
    dates = [e["date_echeance"] for e in _echeances(ctx, fin_mois)]
    if dates != attendu:
        return False, "Relancé en fin d'année, le traitement doit compléter les douze mois, sans double ni décalage."
    dates = [e["date_echeance"] for e in _echeances(ctx, trimestre)]
    if dates != [f"{an}-02-15", f"{an}-05-15", f"{an}-08-15"]:
        return False, "Contrat trimestriel du 15 février au 30 septembre : trois échéances attendues, aux bonnes dates."
    return True, "Les dates suivent la première échéance, sans dépasser la fin du contrat."


@_controle
def relance(ctx):
    an = _annee(ctx)
    contrat, ids = _dues(ctx, an, 2)
    ctx.odoo.call("prime.contrat", "write", ids=[contrat], vals={"montant_prime": 12_000})
    for _ in range(2):
        _genere(ctx, f"{an}-03-28")
    lignes = _echeances(ctx, contrat)
    if len(lignes) != 3:
        return False, f"Après deux relances : {len(lignes)} échéances au lieu de 3."
    if [e["montant"] for e in lignes] != [10_000, 10_000, 12_000] or [e["id"] for e in lignes[:2]] != ids:
        return False, "La prime est passée à 12 000 : les échéances déjà créées doivent garder 10 000."
    valeurs = {"date_echeance": f"{an}-01-10", "montant": 10_000}
    double, impossible = {**valeurs, "contrat_id": contrat}, {**valeurs, "contrat_id": ABSENT}
    if not _base_refuse(ctx, "prime.echeance", double, impossible, ("contrat_id", "date_echeance")):
        return False, (
            "La base accepte deux échéances du même contrat à la même date. Si vous avez déjà écrit la contrainte, "
            "des doublons l'ont empêchée de s'installer : supprimez-les, puis « Appliquer »."
        )
    return True, "Relancer ne crée rien de plus, et la base refuse un double."


@_controle
def encaissement(ctx):
    an = _annee(ctx)
    contrat, (un, deux, _trois) = _dues(ctx, an)
    premiere = _encaisse(ctx, un, f"TX-{an}-A", f"{an}-01-12")
    recus = _recus(ctx, ("contrat_id", "=", contrat))
    if not premiere["accepte"] or len(recus) != 1 or premiere["recu"] != recus[0]["id"]:
        return False, "Un paiement exact doit être accepté et rendre l'identifiant de son reçu."
    lu = recus[0]
    if (lu["echeance_id"][0], lu["montant"], lu["date_paiement"]) != (un, 10_000, f"{an}-01-12"):
        return False, "Le reçu ne porte pas l'échéance, le montant ou la date du paiement."
    if _echeances(ctx, contrat)[0]["etat"] != "payee":
        return False, "L'échéance encaissée doit être « Payée »."
    seconde = _encaisse(ctx, un, f"TX-{an}-A", f"{an}-01-12")
    if not seconde["accepte"] or seconde["recu"] != premiere["recu"]:
        return False, "La même notification, reçue deux fois, doit rendre le même reçu."
    if len(_journal(ctx, contrat, "encaissement")) > 1:
        return False, "Une notification répétée a été journalisée comme un second encaissement."
    cas = (
        (un, f"TX-{an}-B", 10_000, "une échéance déjà payée, avec une autre référence"),
        (deux, f"TX-{an}-A", 10_000, "une référence déjà utilisée sur une autre échéance"),
        (deux, f"TX-{an}-C", 9_000, "un montant différent de l'échéance"),
        (deux, "", 10_000, "une référence vide"),
    )
    for echeance, reference, montant, texte in cas:
        reponse = _encaisse(ctx, echeance, reference, f"{an}-02-12", montant=montant)
        if reponse["accepte"] or reponse["recu"]:
            return False, f"Accepté à tort : {texte}."
        if not reponse["motif"]:
            return False, f"Refusé sans motif : {texte}."
    if len(_recus(ctx, ("contrat_id", "=", contrat))) != 1 or _echeances(ctx, contrat)[1]["etat"] != "due":
        return False, "Un refus a créé un reçu ou marqué une échéance payée."
    return True, "Une notification répétée rend le même reçu, un cas anormal reçoit une réponse motivée."


@_controle
def numeros(ctx):
    an = _annee(ctx)
    _contrat_id, (un, deux, trois) = _dues(ctx, an)
    premier = _encaisse(ctx, un, f"NU-{an}-1", f"{an}-01-12")
    for essai in range(2):
        _encaisse(ctx, deux, f"NU-{an}-R{essai}", f"{an}-02-12", montant=1)
    _encaisse(ctx, un, f"NU-{an}-1", f"{an}-01-12")
    second = _encaisse(ctx, deux, f"NU-{an}-2", f"{an}-12-31")
    suivant = _encaisse(ctx, trois, f"NU-{an}-3", f"{an + 1}-01-02")
    noms = {r["id"]: r["name"] for r in _recus(ctx, ("id", "in", [r["recu"] for r in (premier, second, suivant)]))}
    trouve = [noms.get(r["recu"], "aucun") for r in (premier, second, suivant)]
    attendu = [f"REC/{an}/00001", f"REC/{an}/00002", f"REC/{an + 1}/00001"]
    if trouve != attendu:
        return False, f"Numéros obtenus : {', '.join(trouve)}. Attendus : {', '.join(attendu)}."
    if ctx.odoo.search_count("ir.sequence", [("prefix", "=like", "REC/%"), ("implementation", "=", "standard")]):
        return False, "La séquence des reçus perd un numéro quand un paiement est annulé en cours de route."
    valeurs = {"montant": 10_000, "moyen": "mobile", "date_paiement": f"{an}-02-01"}
    libre = {"name": f"CTRL-{an}", "reference": f"LIBRE-{an}"}
    impossible = {**valeurs, **libre, "echeance_id": ABSENT}
    doubles = (
        ({"name": attendu[0], "reference": f"AUTRE-{an}"}, "avec le même numéro", "name"),
        ({"name": f"CTRL-{an}-B", "reference": f"NU-{an}-1"}, "pour la même référence de transaction", "reference"),
    )
    for double, texte, colonne in doubles:
        ligne = {**valeurs, **double, "echeance_id": trois}
        if not _base_refuse(ctx, "prime.recu", ligne, impossible, (colonne,)):
            return False, (
                f"La base accepte deux reçus {texte}. Si la contrainte est déjà écrite, des doublons l'ont empêchée "
                "de s'installer."
            )
    return True, "Les numéros se suivent, repartent à 1 chaque année et la base refuse les doubles."


@_controle
def recu_definitif(ctx):
    an = _annee(ctx)
    _contrat_id, (un, *_reste) = _dues(ctx, an)
    recu = _encaisse(ctx, un, f"DE-{an}", f"{an}-01-12")["recu"]
    if not recu:
        return False, "Un paiement exact n'a pas rendu de reçu."
    _refuse(ctx.odoo, "prime.recu", "write", ids=[recu], vals={"montant": 1})
    lignes = _recus(ctx, ("id", "=", recu))
    if not lignes or lignes[0]["montant"] != 10_000:
        return False, "L'administrateur a pu modifier le montant d'un reçu émis."
    _refuse(ctx.odoo, "prime.recu", "unlink", ids=[recu])
    if not _recus(ctx, ("id", "=", recu)):
        return False, "L'administrateur a pu supprimer un reçu émis."
    return True, "Un reçu émis ne se modifie pas et ne se supprime pas."


@_controle
def journal(ctx):
    an = _annee(ctx)
    contrat, (un, deux) = _dues(ctx, an, 2)
    if len(_journal(ctx, contrat, "echeance")) != 2:
        return False, "Deux échéances créées : il faut deux lignes « Échéance créée » dans le journal."
    auteur = ctx.odoo.search_read("res.users", [("login", "=", MIREILLE)], ["id"])[0]["id"]
    _encaisse(ctx, un, f"JO-{an}-1", f"{an}-01-12")
    _encaisse(ctx, deux, f"JO-{an}-2", f"{an}-02-12", montant=4_000)
    refus = _journal(ctx, contrat, "refus")
    if len(refus) != 1 or f"JO-{an}-2" not in (refus[0]["detail"] or ""):
        return False, "Un paiement refusé doit laisser une ligne « refus », avec la référence reçue dans le détail."
    ecrire = {"ids": [contrat], "vals": {"montant_prime": 12_500, "etat": "vigueur"}}
    ctx.as_user(MIREILLE).call("prime.contrat", "write", **ecrire)
    modifs = _journal(ctx, contrat, "modification")
    if len(modifs) != 1 or modifs[0]["champ"] != "montant_prime":
        return False, "Prime changée, état réenregistré à l'identique : une seule ligne « modification » est attendue."
    avant, apres = (
        "".join(c for c in modifs[0][champ] or "" if c.isdigit()) for champ in ("ancienne_valeur", "nouvelle_valeur")
    )
    if not avant.startswith("10000") or not apres.startswith("12500"):
        return False, "La ligne « modification » doit porter l'ancienne prime (10000) et la nouvelle (12500)."
    ctx.as_user(MIREILLE).call("prime.contrat", "write", ids=[contrat], vals={"etat": "suspendu"})
    if [m["champ"] for m in _journal(ctx, contrat, "modification")] != ["montant_prime", "etat"]:
        return False, "Le changement d'état du contrat n'est pas dans le journal."
    lignes = _journal(ctx, contrat, "encaissement") + refus + modifs
    if len(lignes) != 3 or any(ligne["auteur_id"][0] != auteur for ligne in lignes):
        return False, "Mireille a encaissé, essuyé un refus et modifié la prime : elle doit être l'auteur des lignes."
    return True, "Chaque opération laisse une ligne, au nom de la personne qui a agi."


@_controle
def journal_protege(ctx):
    an = _annee(ctx)
    contrat = _contrat(ctx, f"{an}-01-10", f"{an}-12-31")
    ctx.odoo.call("prime.contrat", "write", ids=[contrat], vals={"montant_prime": 11_000})
    lignes = _journal(ctx, contrat, "modification")
    if not lignes:
        return False, "Aucune ligne de journal après un changement de prime : rien à protéger pour l'instant."
    domaine = [("id", "=", lignes[0]["id"])]
    _refuse(ctx.odoo, "prime.journal", "write", ids=[lignes[0]["id"]], vals={"nouvelle_valeur": "TRUQUÉ"})
    if ctx.odoo.search_read("prime.journal", domaine, ["nouvelle_valeur"])[0]["nouvelle_valeur"] == "TRUQUÉ":
        return False, "L'administrateur a pu réécrire une ligne du journal."
    _refuse(ctx.odoo, "prime.contrat", "unlink", ids=[contrat])
    if not ctx.odoo.search_count("prime.journal", domaine):
        return False, "Supprimer le contrat a fait disparaître ses lignes de journal."
    _refuse(ctx.odoo, "prime.journal", "unlink", ids=[lignes[0]["id"]])
    if not ctx.odoo.search_count("prime.journal", domaine):
        return False, "L'administrateur a pu supprimer une ligne du journal."
    return True, "Le journal ne se réécrit pas, même en supprimant le contrat."


@_controle
def guichet(ctx):
    an = _annee(ctx)
    contrat, (un, deux) = _dues(ctx, an, 2)
    if not _encaisse(ctx, un, f"GU-{an}-1", f"{an}-01-12", moyen="especes")["accepte"]:
        return False, "Mireille n'a pas pu encaisser une échéance au guichet."
    mireille = ctx.as_user(MIREILLE)
    for modele in ("prime.contrat", "prime.echeance", "prime.recu", "prime.journal"):
        if not mireille.search_count(modele, []):
            return False, f"Mireille ne voit rien dans « {modele} » : elle doit pouvoir tout lire."
    faux = {
        "prime.recu": {
            "name": f"FAUX/{an}", "echeance_id": deux, "montant": 10_000, "reference": f"FAUX-{an}",
            "moyen": "especes", "date_paiement": f"{an}-02-12",
        },
        "prime.journal": {"contrat_id": contrat, "operation": "encaissement", "auteur_id": 1, "detail": "Faux"},
    }  # fmt: skip
    for modele, valeurs in faux.items():
        if not _refuse(mireille, modele, "create", vals_list=[valeurs]):
            nom = "un reçu" if modele == "prime.recu" else "une ligne de journal"
            return False, f"Mireille a pu créer {nom} à la main."
    _refuse(mireille, "prime.echeance", "write", ids=[deux], vals={"etat": "payee"})
    if _echeances(ctx, contrat)[1]["etat"] != "due":
        return False, "Mireille a pu marquer une échéance payée, sans encaissement ni reçu."
    return True, "Mireille encaisse et lit tout, sans pouvoir fabriquer une preuve."


def contrats(ctx):
    if not _installe(ctx):
        return True, "Rien à signaler : le module n'est pas encore installé."
    champs = ["name", "montant_prime", "periodicite", "date_debut", "date_fin", "etat"]
    trouve = {
        c["name"]: tuple(c[champ] for champ in champs[1:])
        for c in ctx.odoo.search_read("prime.contrat", [("name", "in", list(CONTRATS))], champs)
    }
    for nom, attendu in CONTRATS.items():
        if trouve.get(nom) != attendu:
            return False, f"Le contrat {nom} a changé : remettez les valeurs de data/contrats.xml."
    return True, "Les contrats de l'entreprise sont intacts."


CHECKS = [
    ("echeances", "Dates des échéances", echeances),
    ("relance", "Relance sans doublon", relance),
    ("encaissement", "Notifications répétées et refus", encaissement),
    ("numeros", "Numéros de reçu sans trou", numeros),
    ("recu-definitif", "Reçu définitif", recu_definitif),
    ("journal", "Journal complet, avec le bon auteur", journal),
    ("journal-protege", "Journal non modifiable", journal_protege),
    ("guichet", "Droits du guichet", guichet),
    ("garde-contrats", "Contrats de 2027 intacts", contrats),
]
