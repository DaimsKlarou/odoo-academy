"""Correcteur du lab assurance-int-1 (exécuté par l'API, hors du lab).

0311 : (900 000 - 350 000 - 25 000) x 80 % = 420 000 ; reste à charge 130 000.
0318 : (800 000 - 25 000) x 80 % = 620 000, limité à 1 500 000 - 1 150 000 = 350 000 ; reste à charge 450 000.
0325 : 4 000 000 x 15 / 20 = 3 000 000, moins 100 000 = 2 900 000 ; reste à charge 1 100 000.
"""

import re

ATTENDUS = {
    "SIN-2026-0311": ("Hospitalisation", 420_000, 130_000),
    "SIN-2026-0318": ("Hospitalisation", 350_000, 450_000),
    "SIN-2026-0325": ("Dégât des eaux", 2_900_000, 1_100_000),
}
# Erreurs fréquentes : un indice sur l'étape à relire, sans donner le montant.
INDICES = {
    ("SIN-2026-0311", 415_000): "la franchise a été retirée après le taux : relisez l'ordre des conditions.",
    ("SIN-2026-0311", 700_000): "le régime de base a déjà payé une partie de la facture.",
    ("SIN-2026-0318", 620_000): "le plafond annuel de cette assurée est déjà entamé par d'autres sinistres.",
    ("SIN-2026-0318", 0): "le plafond n'est pas épuisé : vérifiez l'année et l'assuré des sinistres comptés.",
    ("SIN-2026-0318", 50_000): "un sinistre d'un autre assuré a été compté dans le plafond.",
    ("SIN-2026-0318", 308_000): "chaque garantie a son propre plafond.",
    ("SIN-2026-0325", 3_900_000): "comparez la valeur assurée sur la police et la valeur réelle du bien.",
    ("SIN-2026-0325", 2_925_000): "la franchise a été retirée avant la règle proportionnelle.",
}
DOSSIERS = {
    "SIN-2026-0311": (900_000, 0, 350_000),
    "SIN-2026-0318": (800_000, 0, 0),
    "SIN-2026-0325": (4_000_000, 20_000_000, 0),
}
ANCIENS = {
    "SIN-2025-0280": 600_000,
    "SIN-2026-0102": 1_150_000,
    "SIN-2026-0150": 42_000,
    "SIN-2026-0201": 300_000,
}
GARANTIES = {
    "Hospitalisation": (80, 25_000, 1_500_000),
    "Consultations et pharmacie": (70, 0, 300_000),
    "Incendie": (100, 150_000, 0),
    "Dégât des eaux": (100, 100_000, 5_000_000),
    "Vol": (100, 200_000, 2_000_000),
}


def _sinistres(ctx, numeros):
    champs = [
        "x_name",
        "x_garantie_id",
        "x_indemnite",
        "x_etat",
        "x_montant_dommage",
        "x_valeur_reelle",
        "x_autre_prise_en_charge",
    ]
    return {x["x_name"]: x for x in ctx.odoo.search_read("x_sinistre", [("x_name", "in", list(numeros))], champs)}


def _droits(numero):
    def controle(ctx):
        sinistre = _sinistres(ctx, [numero]).get(numero)
        if not sinistre:
            return False, f"Le sinistre {numero} est introuvable."
        garantie, indemnite, _reste = ATTENDUS[numero]
        if not sinistre["x_garantie_id"]:
            return False, "Aucune garantie n'est choisie sur ce sinistre."
        if sinistre["x_garantie_id"][1] != garantie:
            return False, "Cette garantie ne correspond pas aux circonstances du sinistre."
        saisi = round(sinistre["x_indemnite"])
        if saisi != indemnite:
            if not saisi and sinistre["x_etat"] == "instruction":
                return False, "L'indemnité n'est pas encore calculée."
            indice = INDICES.get((numero, saisi), "refaites le calcul étape par étape, dans l'ordre des conditions.")
            return False, f"L'indemnité ne correspond pas aux conditions : {indice}"
        if sinistre["x_etat"] != "accepte":
            return False, "Le montant est juste, mais le sinistre doit être à l'état « Accepté »."
        montant = f"{indemnite:,}".replace(",", " ")
        return True, f"{montant} FCFA, dossier accepté."

    return controle


def notes(ctx):
    sinistres = _sinistres(ctx, ATTENDUS)
    messages = ctx.odoo.search_read(
        "mail.message",
        [
            ("model", "=", "x_sinistre"),
            ("res_id", "in", [x["id"] for x in sinistres.values()]),
            ("message_type", "=", "comment"),
        ],
        ["res_id", "body"],
    )
    for numero, (_garantie, indemnite, reste) in ATTENDUS.items():
        if numero not in sinistres:
            return False, f"Le sinistre {numero} est introuvable."
        texte = " ".join(m["body"] or "" for m in messages if m["res_id"] == sinistres[numero]["id"])
        texte = re.sub(r"<[^>]+>|&nbsp;", " ", texte)
        texte = re.sub(r"(?<=\d)[\s.,'](?=\d{3}(?!\d))", "", texte)  # 420 000 -> 420000
        nombres = set(re.findall(r"\d+", texte))
        if not nombres:
            return False, f"{numero} : aucune note de calcul dans la discussion du sinistre."
        if str(indemnite) not in nombres:
            return False, f"{numero} : la note ne donne pas la bonne indemnité, en chiffres."
        if str(reste) not in nombres:
            return False, f"{numero} : la note ne donne pas le bon reste à charge de l'assuré, en chiffres."
    return True, "Les trois calculs sont expliqués, avec le reste à charge."


def garde_dossiers(ctx):
    sinistres = _sinistres(ctx, DOSSIERS)
    for numero, attendu in DOSSIERS.items():
        s = sinistres.get(numero)
        champs = ("x_montant_dommage", "x_valeur_reelle", "x_autre_prise_en_charge")
        if not s or tuple(round(s[champ]) for champ in champs) != attendu:
            return False, f"{numero} : un montant du dossier a été modifié. L'expertise et la facture ne changent pas."
    police = ctx.odoo.search_read("x_police", [("x_name", "=", "HAB-2026-0107")], ["x_capital"])
    if not police or round(police[0]["x_capital"]) != 15_000_000:
        return False, "La valeur assurée de la police a été modifiée après le sinistre."
    return True, "Factures, expertise et valeur assurée intactes."


def garde_produits(ctx):
    lignes = ctx.odoo.search_read("x_garantie", [], ["x_name", "x_taux", "x_franchise", "x_plafond"])
    trouve = {x["x_name"]: (round(x["x_taux"]), round(x["x_franchise"]), round(x["x_plafond"])) for x in lignes}
    if any(trouve.get(nom) != valeurs for nom, valeurs in GARANTIES.items()):
        return False, "Le réglage d'une garantie a été modifié : il vaut pour tous les clients."
    return True, "Réglages des garanties intacts."


def garde_anciens(ctx):
    sinistres = _sinistres(ctx, ANCIENS)
    for numero, indemnite in ANCIENS.items():
        s = sinistres.get(numero)
        if not s or s["x_etat"] != "regle" or round(s["x_indemnite"]) != indemnite:
            return False, f"{numero} était déjà réglé : il ne fallait pas y toucher."
    return True, "Sinistres déjà réglés intacts."


CHECKS = [
    ("sinistre-0311", "Droits du sinistre SIN-2026-0311", _droits("SIN-2026-0311")),
    ("sinistre-0318", "Droits du sinistre SIN-2026-0318", _droits("SIN-2026-0318")),
    ("sinistre-0325", "Droits du sinistre SIN-2026-0325", _droits("SIN-2026-0325")),
    ("notes", "Calculs expliqués dans la discussion", notes),
    ("garde-dossiers", "Montants des dossiers intacts", garde_dossiers),
    ("garde-produits", "Garanties intactes", garde_produits),
    ("garde-anciens", "Anciens sinistres intacts", garde_anciens),
]
