"""Correcteur du lab controleurs-deb-1 (exécuté par l'API, hors du lab).

Le correcteur joue le rôle du prestataire de paiement : il envoie de vrais appels HTTP au serveur du lab (bonne
signature, fausse signature, corps invalide, doublon) et regarde ce qui a été enregistré. Il lit aussi le code du
contrôleur pour vérifier la comparaison des signatures en temps constant. « garde-serveur » vérifie qu'Odoo répond
encore (il doit réussir avant comme après).
"""

import ast
import hashlib
import hmac
import json
import uuid

from app.labs.odoo_client import OdooError

MODULE = "academy_webhook"
ROUTE = "/webhook/paiement"
CONTROLEURS = "academy_webhook/controllers/"


def _secret(ctx):
    return ctx.odoo.call("ir.config_parameter", "get_param", key="academy.webhook_secret")


def _signature(secret, corps):
    return hmac.new(secret.encode(), corps, hashlib.sha256).hexdigest()


def _envoyer(ctx, corps, signature):
    entetes = {"Content-Type": "application/json"}
    if signature is not None:
        entetes["X-Signature"] = signature
    return ctx.http.post(ROUTE, content=corps, headers=entetes)


def _paiements(ctx, reference):
    try:
        return ctx.odoo.search_read("academy.paiement", [("reference", "=", reference)], ["montant"])
    except OdooError:
        return []


def _corps(reference, montant=15000):
    return json.dumps({"reference": reference, "montant": montant}).encode()


def _pourquoi_pas_200(reponse):
    if reponse.status_code == 404:
        return "La route /webhook/paiement n'existe pas : installez le module avec « Appliquer »."
    texte = reponse.text[:400].lower()
    if reponse.status_code == 400 and ("csrf" in texte or "session expired" in texte):
        return "Odoo refuse le POST faute de jeton CSRF : un webhook externe n'en a pas, désactivez-le pour cette route."
    if reponse.status_code in (401, 403, 302, 303):
        return f"Réponse {reponse.status_code} : la route doit être publique (auth) et accepter la signature valide."
    return f"Réponse {reponse.status_code} au lieu de 200."


def installe(ctx):
    rows = ctx.odoo.search_read("ir.module.module", [("name", "=", MODULE)], ["state"])
    if not rows or rows[0]["state"] != "installed":
        return False, "Le module academy_webhook n'est pas installé : cliquez sur « Appliquer »."
    return True, "Le module academy_webhook est installé."


def paiement_valide(ctx):
    reference = f"CTRL-{uuid.uuid4().hex[:8]}"
    corps = _corps(reference, 15000)
    reponse = _envoyer(ctx, corps, _signature(_secret(ctx), corps))
    if reponse.status_code != 200:
        return False, _pourquoi_pas_200(reponse)
    try:
        statut = reponse.json().get("status")
    except ValueError:
        return False, "La réponse doit être du JSON, par exemple {\"status\": \"ok\"}."
    if statut != "ok":
        return False, f"La réponse doit contenir {{\"status\": \"ok\"}} (reçu : {statut!r})."
    lignes = _paiements(ctx, reference)
    if len(lignes) != 1 or abs(lignes[0]["montant"] - 15000) > 1e-6:
        return False, f"Le paiement {reference} doit être enregistré une fois, avec son montant (trouvé : {lignes})."
    return True, "Un appel signé enregistre le paiement et répond 200 {\"status\": \"ok\"}."


def signature_refusee(ctx):
    secret = _secret(ctx)
    reference = f"CTRL-{uuid.uuid4().hex[:8]}"
    corps = _corps(reference)
    falsifie = _corps(reference, 99999)  # signé pour 15 000 F, mais le montant a été changé en route
    essais = [
        ("sans signature", corps, None),
        ("avec une fausse signature", corps, "0" * 64),
        ("avec le corps modifié après la signature", falsifie, _signature(secret, corps)),
    ]
    for libelle, contenu, signature in essais:
        reponse = _envoyer(ctx, contenu, signature)
        if reponse.status_code == 404:
            return False, "La route /webhook/paiement n'existe pas : installez le module avec « Appliquer »."
        if reponse.status_code != 401:
            return False, f"Un appel {libelle} doit recevoir 401 (reçu : {reponse.status_code})."
    if _paiements(ctx, reference):
        return False, "Un appel mal signé a quand même enregistré un paiement."
    return True, "Les appels sans signature, mal signés ou modifiés reçoivent 401 et n'enregistrent rien."


def corps_invalide(ctx):
    secret = _secret(ctx)
    essais = [
        ("qui n'est pas du JSON", b"ceci n'est pas du JSON"),
        ("sans montant", json.dumps({"reference": f"CTRL-{uuid.uuid4().hex[:8]}"}).encode()),
        ("sans référence", json.dumps({"montant": 1000}).encode()),
    ]
    for libelle, corps in essais:
        reponse = _envoyer(ctx, corps, _signature(secret, corps))  # signé correctement : seul le contenu est en cause
        if reponse.status_code == 404:
            return False, "La route /webhook/paiement n'existe pas : installez le module avec « Appliquer »."
        if reponse.status_code != 400:
            return False, f"Un corps {libelle} (pourtant bien signé) doit recevoir 400 (reçu : {reponse.status_code})."
    return True, "Un corps signé mais invalide reçoit 400."


def idempotence(ctx):
    reference = f"CTRL-{uuid.uuid4().hex[:8]}"
    corps = _corps(reference)
    signature = _signature(_secret(ctx), corps)
    for rang in (1, 2):
        reponse = _envoyer(ctx, corps, signature)
        if reponse.status_code != 200:
            return False, f"Envoi n°{rang} du même paiement : " + _pourquoi_pas_200(reponse)
    nombre = len(_paiements(ctx, reference))
    if nombre != 1:
        return False, f"Le même paiement reçu deux fois a créé {nombre} enregistrement(s) : il en faut un seul."
    return True, "Le même paiement reçu deux fois n'est enregistré qu'une fois."


def comparaison_sure(ctx):
    fichiers = [p for p in ctx.files.paths() if p.startswith(CONTROLEURS) and p.endswith(".py")]
    for chemin in fichiers:
        try:
            arbre = ast.parse(ctx.files.read(chemin) or "")
        except SyntaxError:
            continue
        for noeud in ast.walk(arbre):
            if isinstance(noeud, ast.Call) and getattr(noeud.func, "attr", None) == "compare_digest":
                return True, "Les signatures sont comparées avec hmac.compare_digest."
    return False, "Comparez les signatures avec hmac.compare_digest (temps constant), pas avec « == »."


def garde_serveur(ctx):
    reponse = ctx.http.get("/web/login")
    return reponse.status_code == 200, "Odoo répond." if reponse.status_code == 200 else "Odoo ne répond plus."


CHECKS = [
    ("installe", "Le module est installé dans Odoo", installe),
    ("paiement-valide", "Un appel signé enregistre le paiement", paiement_valide),
    ("signature-refusee", "Signature absente ou fausse : 401", signature_refusee),
    ("corps-invalide", "Corps invalide : 400", corps_invalide),
    ("idempotence", "Même paiement reçu deux fois : un seul", idempotence),
    ("comparaison-sure", "Comparaison en temps constant", comparaison_sure),
    ("garde-serveur", "Odoo répond toujours", garde_serveur),
]
