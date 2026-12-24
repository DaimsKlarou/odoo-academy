"""Correcteur du lab donnees-int-2 (exécuté par l'API, hors du lab).

Fichier de départ : 780 fiches clients actives, soit 760 clients (19 par boutique) et 20 fiches en trop.
- Incomplètes : 30 sans téléphone + 28 sans ville + 30 sans boutique − 10 comptées deux fois (B12) = 78, soit 90,0 %.
- Adresses e-mail différentes : 760 / 780 = 97,4 %. Échantillon : 44 / 50 = 88,0 %.
- Indicatif contraire au pays : 8, soit 772 / 780 = 99,0 %. Vérifiées depuis le 01/01/2026 : 585 / 780 = 75,0 %.
- Boutique la moins complète : B23 (5 fiches complètes sur 19).
Pièges voulus : homonymes à ne pas fusionner, cinq téléphones présents seulement sur la fiche en trop, clients
burkinabè sains, anciennes fiches sans téléphone que la caisse doit encore pouvoir modifier.
Les fiches créées pour l'essai sont supprimées aussitôt.
"""

import html
import re

from app.labs.odoo_client import OdooError

SCORES = {"Complétude": 90.0, "Unicité": 97.4, "Exactitude": 88.0, "Cohérence": 99.0, "Fraîcheur": 75.0}
EN_DOUBLE = [(s, 15) for s in (3, 8, 14, 20, 26)] + [
    (s, 17) for s in (1, 2, 4, 6, 7, 9, 10, 13, 15, 18, 19, 22, 25, 29, 33)
]
SANS_BOUTIQUE = [f"B{s:02d}-{n:04d}" for s in (12, 17, 28) for n in range(1, 11)]
SANS_VILLE = [
    f"B{s:02d}-{n:04d}" for s, dernier in ((12, 10), (5, 6), (23, 8), (31, 4)) for n in range(1, dernier + 1)
]
SANS_TELEPHONE = {f"B23-{n:04d}" for n in range(13, 19)} | {
    f"B{s:02d}-0015" for s in range(1, 28) if s not in (12, 17, 23)
}
RETROUVES = {f"B{s:02d}-0015" for s in (3, 8, 14, 20, 26)}
A_RAPPELER = SANS_TELEPHONE - RETROUVES
BURKINA = {f"B{s:02d}-0012" for s in (30, 32, 34, 36, 38, 40)} | {f"B{s:02d}-0014" for s in (30, 32, 34)}
PAYS_FAUX = {"B35-0012", "B37-0012"}
HOMONYMES = {"B11-0016": "Awa Traoré", "B27-0016": "Awa Traoré", "B21-0016": "Yao Kouadio", "B34-0016": "Yao Kouadio"}
ESSAI = "controle.zephyr"  # début des adresses e-mail créées par le correcteur
CHAMPS = ["name", "ref", "email", "phone", "city", "country_id", "x_boutique_id", "category_id"]


def _telephone(ref):
    s, n = int(ref[1:3]), int(ref[4:])
    rang = (s - 1) * 19 + n - 1
    fin = f"{(rang * 79_193 + 123_457) % 10**6:06d}"
    return "22670" + fin if ref in BURKINA else "225" + ("0707", "0505", "0101")[rang % 3] + fin


def _chiffres(texte):
    return re.sub(r"\D", "", texte or "")


def _clients(ctx):
    """Fiches clients actives portant un code, rangées par code."""
    rows = ctx.odoo.search_read("res.partner", [("x_nature", "=", "client"), ("ref", "=like", "B%-%")], CHAMPS)
    return {r["ref"]: r for r in rows}


def _boutiques(ctx):
    rows = ctx.odoo.search_read("res.partner", [("x_nature", "=", "boutique")], ["ref", "city"])
    return {r["ref"]: r for r in rows}


def note(ctx):
    fiche = ctx.odoo.search_read("res.partner", [("name", "=", "Rachelle Aké")], ["id"])
    if not fiche:
        return False, "La fiche contact de Mme Rachelle Aké est introuvable."
    rows = ctx.odoo.search_read(
        "mail.message",
        [("model", "=", "res.partner"), ("res_id", "=", fiche[0]["id"]), ("message_type", "=", "comment")],
        ["body"],
        order="id",
    )
    texte = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", r["body"] or "")) for r in rows)
    texte = re.sub(r"\s+", " ", texte)
    if not texte.strip():
        return False, "Aucune note sur la fiche contact de Mme Rachelle Aké."
    absents, faux = [], []
    for libelle, attendu in SCORES.items():
        valeurs = re.findall(rf"{libelle}\s*:\s*(\d+(?:[.,]\d+)?)", texte, re.IGNORECASE)
        if not valeurs:
            absents.append(libelle)
        elif abs(float(valeurs[-1].replace(",", ".")) - attendu) > 0.11:
            faux.append(libelle)
    if absents:
        return False, f"Ligne absente ou mal libellée dans la note : {', '.join(absents)}."
    if faux:
        return False, f"Valeur à revoir : {', '.join(faux)}. Relisez la définition, et mesurez l'état de départ."
    pire = re.findall(r"moins complète\s*:\s*(B\d{2})", texte, re.IGNORECASE)
    if not pire or pire[-1].upper() != "B23":
        return False, "Les cinq critères sont justes, mais pas la boutique la moins complète (ligne et code attendus)."
    return True, "Cinq critères bien mesurés, et la boutique la plus en difficulté est identifiée."


def doublons(ctx):
    restants = 0
    for s, n in EN_DOUBLE:
        fiches = ctx.odoo.search_read(
            "res.partner",
            [("email", "=ilike", f"client.b{s:02d}.{n:02d}@example.com"), ("x_nature", "=", "client")],
            ["ref"],
        )
        restants += len(fiches) != 1 or fiches[0]["ref"] != f"B{s:02d}-{n:04d}"
    if restants:
        return False, f"{restants} client(s) n'ont pas encore une fiche unique portant leur code client."
    clients = _clients(ctx)
    perdus = [r for r in RETROUVES if _chiffres(clients[r]["phone"]) != _telephone(r)]
    if perdus:
        return False, f"{len(perdus)} téléphone(s) n'existaient que sur la fiche en trop : ils ont été perdus."
    return True, "Une fiche par client, sans information perdue."


def rattachement(ctx):
    clients, boutiques = _clients(ctx), _boutiques(ctx)
    sans = [r for r in SANS_BOUTIQUE if r not in clients or not clients[r]["x_boutique_id"]]
    if sans:
        return False, f"{len(sans)} client(s) n'ont toujours pas de boutique."
    if any(clients[r]["x_boutique_id"][0] != boutiques[r[:3]]["id"] for r in SANS_BOUTIQUE):
        return False, "Des clients ont reçu une boutique qui ne correspond pas à leur code."
    vides = [r for r in SANS_VILLE if r not in clients or not clients[r]["city"]]
    if vides:
        return False, f"{len(vides)} client(s) n'ont toujours pas de ville."
    if any(clients[r]["city"].strip().lower() != boutiques[r[:3]]["city"].lower() for r in SANS_VILLE):
        return False, "Des clients ont reçu une ville qui n'est pas celle de leur boutique."
    return True, "Boutiques et villes complétées."


def _codes_pays(ctx):
    rows = ctx.odoo.search_read("res.country", [("code", "in", ["CI", "BF"])], ["code"])
    return {r["id"]: r["code"] for r in rows}


def pays(ctx):
    clients, codes = _clients(ctx), _codes_pays(ctx)
    faux = 0
    for ref in sorted(BURKINA | PAYS_FAUX):
        attendu = "BF" if ref in BURKINA else "CI"
        faux += ref not in clients or codes.get((clients[ref]["country_id"] or [0])[0]) != attendu
    if faux:
        return False, f"{faux} client(s) ont un pays que l'indicatif de leur téléphone contredit."
    return True, "Pays et indicatifs disent la même chose."


def a_rappeler(ctx):
    rows = ctx.odoo.search_read("res.partner", [("category_id.name", "=", "À rappeler")], ["ref"])
    trouves = {r["ref"] for r in rows}
    if A_RAPPELER - trouves:
        return False, f"{len(A_RAPPELER - trouves)} client(s) sans téléphone n'ont pas l'étiquette « À rappeler »."
    if trouves - A_RAPPELER:
        return False, "Des fiches portent « À rappeler » alors que leur numéro est connu."
    return True, "Les 25 clients à rappeler sont signalés."


# --- Essais de saisie, avec les droits réels de la caissière et de la logistique.


def _nettoyer(ctx):
    restes = ctx.odoo.search_read(
        "res.partner", [("name", "=like", "Essai du correcteur%"), ("active", "in", [True, False])], ["id"]
    )
    if restes:
        ctx.odoo.call("res.partner", "unlink", ids=[r["id"] for r in restes])


def _essayer(ctx, login, **valeurs):
    """Tente une création puis efface la fiche. Renvoie (acceptée, message d'Odoo)."""
    try:
        ctx.as_user(login).call(
            "res.partner", "create", vals_list=[{"name": "Essai du correcteur", **valeurs}]
        )
        return True, ""
    except OdooError as erreur:
        return False, erreur.message
    finally:
        _nettoyer(ctx)


def _bonne_fiche(ctx, **valeurs):
    return {
        "x_nature": "client",
        "phone": "+225 07 07 99 9901",
        "city": "Bouaké",
        "country_id": next(i for i, code in _codes_pays(ctx).items() if code == "CI"),
        "x_boutique_id": _boutiques(ctx)["B07"]["id"],
        "email": f"{ESSAI}@example.com",
        **valeurs,
    }


def _modifier(ctx, ref, **valeurs):
    """Tente une modification par la caissière, puis remet la valeur de départ. Renvoie True si elle est acceptée."""
    [avant] = ctx.odoo.search_read("res.partner", [("ref", "=", ref)], list(valeurs))
    ids = [avant["id"]]
    remise = {k: v[0] if isinstance(v, list) else v for k, v in avant.items() if k in valeurs}
    try:
        ctx.as_user("caisse.b07").call("res.partner", "write", ids=ids, vals=valeurs)
    except OdooError:
        return False
    ctx.odoo.call("res.partner", "write", ids=ids, vals=remise)
    return True


CAISSE_BLOQUEE = "La caissière B07 ne peut plus créer une bonne fiche client : l'essai ne prouve rien."


def refus_incomplet(ctx):
    if not _essayer(ctx, "caisse.b07", **_bonne_fiche(ctx))[0]:
        return False, CAISSE_BLOQUEE
    for champ, nom in (("phone", "téléphone"), ("city", "ville"), ("x_boutique_id", "boutique")):
        if _essayer(ctx, "caisse.b07", **_bonne_fiche(ctx, **{champ: False}))[0]:
            return False, f"La caissière a pu créer un client sans {nom}, sans passer par l'écran."
    return True, "Odoo refuse une nouvelle fiche client incomplète."


def refus_effacement(ctx):
    if not _modifier(ctx, "B01-0002", street="Rue de l'essai"):
        return False, "La caissière B07 ne peut plus modifier une fiche client saine."
    for champ, nom in (("phone", "téléphone"), ("city", "ville"), ("x_boutique_id", "boutique")):
        if _modifier(ctx, "B01-0002", **{champ: False}):
            return False, f"La caissière a pu effacer un champ obligatoire d'une fiche complète : {nom}."
    return True, "Un champ obligatoire ne peut plus être vidé."


def refus_doublon(ctx):
    if not _essayer(ctx, "caisse.b07", **_bonne_fiche(ctx))[0]:
        return False, CAISSE_BLOQUEE
    if _essayer(ctx, "caisse.b07", **_bonne_fiche(ctx, email="client.b02.05@example.com"))[0]:
        return False, "La caissière a pu créer un client avec l'e-mail d'un autre client."
    if _modifier(ctx, "B01-0002", email="client.b02.05@example.com"):
        return False, "Le doublon est refusé à la création. À la modification, l'e-mail d'un autre client passe encore."
    return True, "Un e-mail déjà utilisé est refusé."


def logistique(ctx):
    client = ctx.as_user("logistique")
    try:
        lisibles = client.search_count("res.partner", [("x_nature", "=", "client")])
    except OdooError:
        lisibles = 0
    if lisibles < 700:
        return False, "L'équipe logistique ne peut plus consulter les contacts : elle en a besoin."
    if _essayer(ctx, "logistique", x_nature="fournisseur")[0]:
        return False, "L'équipe logistique peut encore créer un contact."
    [fiche] = ctx.odoo.search_read("res.partner", [("ref", "=", "B01-0002")], ["street"])
    try:
        client.call("res.partner", "write", ids=[fiche["id"]], vals={"street": "Essai"})
    except OdooError:
        return True, "L'équipe logistique consulte les contacts sans pouvoir les changer."
    ctx.odoo.call("res.partner", "write", ids=[fiche["id"]], vals={"street": fiche["street"]})
    return False, "L'équipe logistique peut encore modifier un contact."


def bonnes_fiches(ctx):
    essais = (
        (_bonne_fiche(ctx), "une fiche client complète"),
        (_bonne_fiche(ctx, email=False), "un client sans adresse e-mail"),
        ({"x_nature": "fournisseur", "is_company": True}, "un fournisseur sans boutique ni téléphone"),
        ({}, "un simple contact, sans nature"),
    )
    for valeurs, nom in essais:
        if not _essayer(ctx, "caisse.b07", **valeurs)[0]:
            return False, f"Odoo refuse maintenant {nom} : la règle est trop large."
    return True, "Les bonnes fiches, les fournisseurs et les autres contacts passent toujours."


def anciennes_fiches(ctx):
    # B16-0015 n'a pas de téléphone, avant comme après les corrections.
    if not _modifier(ctx, "B16-0015", street="Rue de l'essai"):
        return False, "La caissière ne peut plus changer l'adresse d'un ancien client dont le téléphone manque."
    return True, "Les anciennes fiches incomplètes restent modifiables."


def fichier_sain(ctx):
    clients = _clients(ctx)
    if len(clients) != 760:
        return False, f"Il devrait rester 760 clients avec leur code, il y en a {len(clients)} (actifs)."
    if any(clients[ref]["name"] != nom for ref, nom in HOMONYMES.items()):
        return False, "Des clients qui portent seulement le même nom ont été modifiés ou fusionnés."
    for ref, fiche in clients.items():
        s, n = int(ref[1:3]), int(ref[4:])
        if (fiche["email"] or "").lower() != f"client.b{s:02d}.{n:02d}@example.com":
            return False, "Des adresses e-mail de clients ont changé."
        numero = _chiffres(fiche["phone"])
        if numero != ("" if ref in A_RAPPELER else _telephone(ref)) and not (ref in RETROUVES and not numero):
            return False, f"Le téléphone du client {ref} a été inventé, effacé ou modifié."
    if len(_boutiques(ctx)) != 40:
        return False, "Il manque une boutique."
    return True, "760 clients et 40 boutiques, numéros et adresses e-mail d'origine."


CHECKS = [
    ("note", "Cinq critères mesurés avant correction", note),
    ("doublons", "Une seule fiche par client", doublons),
    ("rattachement", "Boutiques et villes complétées", rattachement),
    ("pays", "Pays cohérent avec le téléphone", pays),
    ("rappeler", "Clients à rappeler signalés", a_rappeler),
    ("refus-incomplet", "Fiche incomplète refusée", refus_incomplet),
    ("refus-effacement", "Champ obligatoire impossible à vider", refus_effacement),
    ("refus-doublon", "E-mail déjà utilisé refusé", refus_doublon),
    ("logistique", "Logistique en lecture seule", logistique),
    ("garde-bonnes-fiches", "Bonnes fiches toujours acceptées", bonnes_fiches),
    ("garde-anciennes", "Anciennes fiches encore modifiables", anciennes_fiches),
    ("garde-fichier", "Clients, numéros et e-mails intacts", fichier_sain),
]
