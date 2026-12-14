"""Correcteur du lab python-deb-1 (exécuté par l'API, hors du lab).

Le correcteur appelle les fonctions de l'apprenant par l'API d'Odoo avec ses propres données de test (celles du
ticket ne suffisent pas) et lit `express.py` pour vérifier l'héritage. Toute façon correcte d'écrire les fonctions
est acceptée. « garde-serveur » vérifie qu'Odoo répond encore (il doit réussir avant comme après).
"""

import ast

from app.labs.odoo_client import OdooError

MODULE = "academy_livraison"
MODEL = "academy.livraison"
EXPRESS = "academy_livraison/models/express.py"

COLIS = [
    {"commune": " cocody ", "poids": 2.5},
    {"commune": "COCODY", "poids": 1.5},
    {"commune": "yopougon", "poids": 4},
    {"commune": "Abobo", "poids": 0},
    {"commune": "Plateau", "poids": -3},
    {"commune": "port-bouët", "poids": 6},
    {"commune": "Port-Bouët", "poids": 1},
]
COLIS_ATTENDU = {"Cocody": 4.0, "Yopougon": 4.0, "Port-Bouët": 7.0}
TARIFS = [(1, 1500), (5, 1500), (5.2, 1700), (6, 1700), (7, 1900), (12, 2900), (20.5, 4700)]
ABSENT = "Le module n'est pas installé : cliquez sur « Appliquer »."


def _appel(ctx, methode, **kwargs):
    """(réussi, valeur ou message) : un module absent ou une fonction qui plante est une réponse, pas un incident."""
    try:
        return True, ctx.odoo.call(MODEL, methode, **kwargs)
    except OdooError as exc:
        if exc.status == 404:
            return False, ABSENT
        return False, f"Odoo a répondu une erreur : {exc.message}"


def _presque(a, b):
    return isinstance(a, int | float) and abs(a - b) < 1e-6


def installe(ctx):
    rows = ctx.odoo.search_read("ir.module.module", [("name", "=", MODULE)], ["state"])
    if not rows or rows[0]["state"] != "installed":
        return False, "Le module academy_livraison n'est pas installé : cliquez sur « Appliquer »."
    return True, "Le module academy_livraison est installé."


def communes(ctx):
    ok, value = _appel(ctx, "poids_par_commune", colis=COLIS)
    if not ok:
        return False, value
    if not isinstance(value, dict):
        return False, f"La fonction doit renvoyer un dictionnaire, elle renvoie {type(value).__name__}."
    if set(value) != set(COLIS_ATTENDU):
        return False, f"Communes obtenues : {sorted(value)}. Attendu : {sorted(COLIS_ATTENDU)} (noms nettoyés, poids nuls ignorés)."
    for commune, poids in COLIS_ATTENDU.items():
        if not _presque(value[commune], poids):
            return False, f"Poids de {commune} : {value[commune]} au lieu de {poids}."
    vide_ok, vide = _appel(ctx, "poids_par_commune", colis=[])
    if not vide_ok or vide != {}:
        return False, "Avec aucun colis, la fonction doit renvoyer un dictionnaire vide."
    return True, "Les poids sont regroupés par commune, noms nettoyés, poids nuls ignorés."


def tarif(ctx):
    for poids, attendu in TARIFS:
        ok, value = _appel(ctx, "tarif", poids_kg=poids)
        if not ok:
            return False, value
        if not _presque(value, attendu):
            return False, f"Tarif pour {poids} kg : {value} F au lieu de {attendu} F."
    return True, "Le tarif est juste de 1 kg à 20,5 kg."


def poids_invalides(ctx):
    for poids in (0, -2, "abc", None):
        ok, value = _appel(ctx, "tarif", poids_kg=poids)
        if ok:
            return False, f"Le poids {poids!r} doit être refusé, mais la fonction renvoie {value}."
        if value == ABSENT:
            return False, value
        if "Poids invalide" not in value:
            return False, f"Le poids {poids!r} doit être refusé avec le message « Poids invalide » (reçu : {value[:120]})."
    return True, "Les poids invalides sont refusés avec « Poids invalide »."


def express(ctx):
    for poids, attendu in [(3, 2250), (7, 2850), (12, 4350)]:
        ok, value = _appel(ctx, "tarif", poids_kg=poids, express=True)
        if not ok:
            return False, value
        if not _presque(value, attendu):
            return False, f"Express pour {poids} kg : {value} F au lieu de {attendu} F."
    ok, value = _appel(ctx, "tarif", poids_kg=3)
    if not ok or not _presque(value, 1500):
        return False, "Sans l'option express, le tarif ne doit pas changer."
    ok, value = _appel(ctx, "tarif", poids_kg=0, express=True)
    if ok:
        return False, "Un poids invalide doit aussi être refusé en livraison express."
    return True, "L'option express majore le tarif de 50 % et n'affecte pas le tarif normal."


def heritage(ctx):
    source = ctx.files.read(EXPRESS)
    if source is None:
        return False, f"Le fichier {EXPRESS} est introuvable."
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return False, f"Erreur de syntaxe dans express.py, ligne {exc.lineno}."
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "tarif":
            appels = [
                n for n in ast.walk(node)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "super"
            ]  # fmt: skip
            if appels:
                return True, "express.py réutilise le tarif d'origine avec super()."
    return False, "Dans express.py, tarif() doit appeler super() pour réutiliser le tarif d'origine."


def garde_serveur(ctx):
    reponse = ctx.http.get("/web/login")
    return reponse.status_code == 200, "Odoo répond." if reponse.status_code == 200 else "Odoo ne répond plus."


CHECKS = [
    ("installe", "Le module est installé dans Odoo", installe),
    ("communes", "Poids regroupés par commune", communes),
    ("tarif", "Tarif de livraison", tarif),
    ("poids-invalides", "Poids invalides refusés", poids_invalides),
    ("express", "Livraison express (+ 50 %)", express),
    ("heritage", "Héritage avec super()", heritage),
    ("garde-serveur", "Odoo répond toujours", garde_serveur),
]
