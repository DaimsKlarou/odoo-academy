"""Correcteur du lab assurance-int-4 (exécuté par l'API, hors du lab).

Le correcteur observe le résultat, pas le code : il crée ses garanties (en administrateur), puis ses contrats et ses
sinistres avec les droits d'Awa, clique sur « Calculer » ou « Valider » et lit les étapes. Tout porte un nom qui débute
par « CTRL » et disparaît après chaque contrôle. Des réglages écrits en dur échouent.
"""

from app.labs.odoo_client import OdooError

MODULE = "calcul_indemnite"
AWA = "awa.sinistres"
ETAPES = ["apres_proportionnelle", "apres_taux", "apres_franchise", "indemnite"]
# Réglages de l'entreprise : (règle proportionnelle, taux, franchise, plafond).
REGLAGES = {
    "Habitation : incendie": (True, 90, 250_000, 5_000_000),
    "Automobile : dommages": (False, 100, 75_000, 0),
    "Santé : soins": (False, 80, 5_000, 1_500_000),
}


class _Echec(Exception):
    """Une réponse claire pour l'apprenant, pas un incident du correcteur."""


def _fr(valeur):
    return f"{valeur:,.2f}".replace(",", " ").removesuffix(".00").replace(".", ",")


def _egal(a, b):
    return abs(a - b) < 0.01


def _installe(ctx):
    rows = ctx.odoo.search_read("ir.module.module", [("name", "=", MODULE)], ["state"])
    return bool(rows) and rows[0]["state"] == "installed"


def _nettoie(ctx):
    for modele in ("indemnite.sinistre", "indemnite.contrat", "indemnite.garantie"):
        try:
            ids = [r["id"] for r in ctx.odoo.search_read(modele, [("name", "=like", "CTRL%")], ["id"])]
            if ids:
                ctx.odoo.call(modele, "unlink", ids=ids)
        except OdooError:
            return  # module absent ou incomplet : le contrôle le dira


def _controle(fonction):
    """Transforme un échec prévu (ou un refus d'Odoo) en réponse lisible, et nettoie avant et après."""

    def lance(ctx):
        if not _installe(ctx):
            return False, "Le module n'est pas installé : cliquez sur « Appliquer »."
        _nettoie(ctx)
        try:
            return fonction(ctx)
        except _Echec as exc:
            return False, str(exc)
        except OdooError as exc:
            return False, f"Odoo a répondu une erreur : {exc.message[:200]}"
        finally:
            _nettoie(ctx)

    return lance


def _garantie(ctx, proportionnelle=False, taux=100, franchise=0, plafond=0):
    valeurs = {
        "name": "CTRL garantie",
        "regle_proportionnelle": proportionnelle,
        "taux": taux,
        "franchise": franchise,
        "plafond": plafond,
    }
    return ctx.odoo.call("indemnite.garantie", "create", vals_list=[valeurs])[0]


def _contrat(ctx, effet="2027-01-01", echeance="2027-12-31", **valeurs):
    valeurs = {"name": "CTRL contrat", "date_effet": effet, "date_echeance": echeance, **valeurs}
    return ctx.as_user(AWA).call("indemnite.contrat", "create", vals_list=[valeurs])[0]


def _sinistre(ctx, contrat, garantie, dommage, date="2027-06-15", valeur_reelle=0, valider=False):
    """Crée un dossier avec les droits d'Awa, le calcule (ou le valide) et rend son id."""
    valeurs = {
        "name": "CTRL sinistre",
        "contrat_id": contrat,
        "garantie_id": garantie,
        "date_survenance": date,
        "montant_dommage": dommage,
        "valeur_reelle": valeur_reelle,
    }
    ident = ctx.as_user(AWA).call("indemnite.sinistre", "create", vals_list=[valeurs])[0]
    ctx.as_user(AWA).call("indemnite.sinistre", "action_valider" if valider else "action_calculer", ids=[ident])
    return ident


def _lit(ctx, sinistre):
    return ctx.odoo.search_read("indemnite.sinistre", [("id", "=", sinistre)], [*ETAPES, "motif", "etat"])[0]


def _indemnite(ctx, *args, **kwargs):
    return _lit(ctx, _sinistre(ctx, *args, **kwargs))["indemnite"]


@_controle
def proportionnelle(ctx):
    avec, sans = _garantie(ctx, proportionnelle=True), _garantie(ctx)
    contrat = _contrat(ctx, valeur_assuree=12_000_000)
    lu = _lit(ctx, _sinistre(ctx, contrat, avec, 3_000_000, valeur_reelle=16_000_000))
    if not any(lu[e] for e in ETAPES):
        return False, "Dommage de 3 000 000 FCFA sur un contrat en cours : toutes les étapes sont à zéro."
    if not _egal(lu["apres_proportionnelle"], 2_250_000):
        return (
            False,
            "Dommage 3 000 000, assuré 12 000 000, valeur réelle 16 000 000 : la première étape vaut "
            f"{_fr(lu['apres_proportionnelle'])}, ce n'est pas exact.",
        )
    if not _egal(lu["indemnite"], 2_250_000):
        return False, "La première étape est juste, mais l'indemnité ne la suit pas."
    if not _egal(_indemnite(ctx, contrat, avec, 3_000_000, valeur_reelle=10_000_000), 3_000_000):
        return False, "Bien assuré au-dessus de sa valeur : l'indemnité ne doit ni augmenter ni baisser."
    if not _egal(_indemnite(ctx, contrat, avec, 3_000_000), 3_000_000):
        return False, "Valeur réelle à 0 : le bien n'est pas expertisé, il ne faut pas réduire."
    if not _egal(_indemnite(ctx, contrat, sans, 3_000_000, valeur_reelle=16_000_000), 3_000_000):
        return False, "Une garantie qui ne prévoit pas la règle proportionnelle a été réduite."
    return True, "La réduction s'applique seulement quand la garantie la prévoit et que le bien est sous-assuré."


@_controle
def taux_franchise(ctx):
    contrat = _contrat(ctx, valeur_assuree=10_000_000)
    lu = _lit(ctx, _sinistre(ctx, contrat, _garantie(ctx, taux=80, franchise=50_000), 400_000))
    if _egal(lu["indemnite"], 280_000):
        return False, "280 000 au lieu de 270 000 : relisez l'ordre du taux et de la franchise dans le ticket."
    if [round(lu[e]) for e in ETAPES] != [400_000, 320_000, 270_000, 270_000]:
        suite = " ; ".join(_fr(lu[e]) for e in ETAPES)
        return False, f"Dommage 400 000, taux 80 %, franchise 50 000 : les étapes affichent {suite}."
    if not _egal(_indemnite(ctx, contrat, _garantie(ctx, taux=70, franchise=20_000), 400_000), 260_000):
        return False, "Avec un taux de 70 % et une franchise de 20 000, le montant ne suit pas les réglages."
    if not _egal(_indemnite(ctx, contrat, _garantie(ctx, taux=80, franchise=50_000), 40_000), 0):
        return False, "Un dommage plus petit que la franchise doit donner 0, jamais un montant négatif."
    if not _egal(_indemnite(ctx, contrat, _garantie(ctx, taux=50), 1_001), 501):
        return False, "500,50 FCFA doit donner 501 : l'arrondi du ticket n'est pas celui de Python."
    tiers = _garantie(ctx, proportionnelle=True, taux=90)
    if not _egal(_indemnite(ctx, contrat, tiers, 1_000_028, valeur_reelle=30_000_000), 300_008):
        return False, "Il y a un franc d'écart sur un calcul à décimales : n'arrondissez qu'une fois, à la fin."
    return True, "Le taux, la franchise et l'arrondi suivent l'ordre du ticket et les réglages de la garantie."


@_controle
def plafond(ctx):
    limite = _garantie(ctx, plafond=1_000_000)
    contrat = _contrat(ctx)
    if not _egal(_indemnite(ctx, contrat, limite, 1_400_000), 1_000_000):
        return False, "Dommage 1 400 000, plafond 1 000 000 : l'indemnité dépasse ou manque le plafond."
    # Le dossier précédent reste à l'état « À calculer » : il ne consomme rien.
    if not _egal(_indemnite(ctx, contrat, limite, 700_000, valider=True), 700_000):
        return False, "Un dossier non validé a été déduit du plafond : seules les indemnités validées comptent."
    if not _egal(_indemnite(ctx, contrat, limite, 600_000, valider=True), 300_000):
        return False, "700 000 sont déjà validés sur 1 000 000 : le second dossier de 600 000 n'en tient pas compte."
    if not _egal(_indemnite(ctx, contrat, limite, 200_000), 0):
        return False, "Le plafond est épuisé : l'indemnité suivante doit être de 0."
    if not _egal(_indemnite(ctx, contrat, _garantie(ctx, plafond=1_000_000), 600_000), 600_000):
        return False, "Une autre garantie du même contrat a son propre plafond."
    if not _egal(_indemnite(ctx, _contrat(ctx), limite, 600_000), 600_000):
        return False, "Un autre contrat a son propre plafond."
    if not _egal(_indemnite(ctx, contrat, _garantie(ctx, plafond=0), 9_000_000), 9_000_000):
        return False, "Un plafond à 0 veut dire « sans plafond »."
    return True, "Le plafond restant tient compte des seules indemnités validées du contrat et de la garantie."


@_controle
def couverture(ctx):
    garantie = _garantie(ctx)
    annuel = {"effet": "2027-03-01", "echeance": "2028-02-29"}
    cas = (
        ({}, "2027-03-01", True, "le jour d'effet"),
        ({}, "2028-02-29", True, "le jour d'échéance"),
        ({}, "2027-02-28", False, "la veille de l'effet"),
        ({}, "2028-03-01", False, "le lendemain de l'échéance"),
        ({"date_resiliation": "2027-09-10"}, "2027-09-09", True, "la veille de la résiliation"),
        ({"date_resiliation": "2027-09-10"}, "2027-09-10", False, "le jour de la résiliation"),
        ({"date_resiliation": "2028-06-01"}, "2028-04-01", False, "après l'échéance, avant une résiliation tardive"),
    )
    for valeurs, jour, couvert, texte in cas:
        lu = _lit(ctx, _sinistre(ctx, _contrat(ctx, **annuel, **valeurs), garantie, 500_000, date=jour))
        if not _egal(lu["indemnite"], 500_000 if couvert else 0):
            verdict = "couvert" if couvert else "non couvert"
            return False, f"Un sinistre survenu {texte} doit être {verdict}."
        if not couvert and any(lu[e] for e in ETAPES):
            return False, f"Un sinistre survenu {texte} n'est pas couvert : toutes ses étapes doivent valoir 0."
        if not couvert and not lu["motif"]:
            return False, "Un sinistre non couvert doit porter un motif : le gestionnaire doit l'expliquer."
        if couvert and lu["motif"]:
            return False, f"Un sinistre survenu {texte} est couvert, il ne doit pas porter de motif."
    return True, "Les dates de couverture sont respectées, au jour près, et le refus est motivé."


@_controle
def validation(ctx):
    garantie = _garantie(ctx, taux=80)
    contrat = _contrat(ctx)
    valide = _sinistre(ctx, contrat, garantie, 500_000, valider=True)
    ouvert = _sinistre(ctx, contrat, garantie, 500_000)
    if not _egal(_lit(ctx, valide)["indemnite"], 400_000):
        return False, "Un dossier validé de 500 000 à 80 % doit porter 400 000."
    ctx.odoo.call("indemnite.garantie", "write", ids=[garantie], vals={"taux": 60})
    # Les deux dossiers sont recalculés ensemble, comme depuis une liste.
    ctx.as_user(AWA).call("indemnite.sinistre", "action_calculer", ids=[valide, ouvert])
    if not _egal(_lit(ctx, ouvert)["indemnite"], 300_000):
        return False, "Le taux est passé à 60 % : un dossier encore ouvert doit suivre au prochain calcul."
    lu = _lit(ctx, valide)
    if not _egal(lu["indemnite"], 400_000) or not _egal(lu["apres_taux"], 400_000):
        return False, "Une indemnité validée a changé après un nouveau calcul : elle a déjà été annoncée au client."
    return True, "Une indemnité validée ne bouge plus, un dossier ouvert suit les réglages."


def _prime(ctx, contrat, acquise, rembourser, texte):
    lu = ctx.odoo.search_read("indemnite.contrat", [("id", "=", contrat)], ["prime_acquise", "prime_a_rembourser"])[0]
    if not _egal(lu["prime_acquise"], acquise):
        raise _Echec(f"{texte} : la prime acquise affiche {_fr(lu['prime_acquise'])}, ce n'est pas exact.")
    if not _egal(lu["prime_a_rembourser"], rembourser):
        raise _Echec(f"{texte} : le remboursement affiche {_fr(lu['prime_a_rembourser'])}, ce n'est pas exact.")


@_controle
def prorata(ctx):
    awa = ctx.as_user(AWA)
    contrat = _contrat(ctx, prime_annuelle=365_000, prime_payee=365_000)
    _prime(ctx, contrat, 365_000, 0, "Contrat sans résiliation")
    awa.call("indemnite.contrat", "write", ids=[contrat], vals={"date_resiliation": "2027-04-11"})
    _prime(ctx, contrat, 100_000, 265_000, "Résiliation saisie après coup, au 11 avril 2027")
    awa.call("indemnite.contrat", "write", ids=[contrat], vals={"prime_payee": 90_000})
    _prime(ctx, contrat, 100_000, 0, "Prime payée ramenée à 90 000")
    awa.call("indemnite.contrat", "write", ids=[contrat], vals={"date_effet": "2027-04-01", "prime_payee": 365_000})
    _prime(ctx, contrat, 13_273, 351_727, "Date d'effet déplacée au 1er avril")
    bissextile = {"effet": "2027-07-01", "echeance": "2028-06-30", "prime_annuelle": 366_000, "prime_payee": 366_000}
    _prime(
        ctx, _contrat(ctx, **bissextile, date_resiliation="2028-03-01"), 244_000, 122_000,
        "Contrat du 1er juillet 2027 au 30 juin 2028, résilié au 1er mars (la période compte 366 jours)",
    )  # fmt: skip
    _prime(ctx, _contrat(ctx, **bissextile, date_resiliation="2028-09-01"), 366_000, 0, "Résiliation après l'échéance")
    _prime(ctx, _contrat(ctx, **bissextile, date_resiliation="2027-06-01"), 0, 366_000, "Résiliation avant l'effet")
    arrondi = _contrat(ctx, prime_annuelle=100_000, prime_payee=50_000, date_resiliation="2027-04-11")
    _prime(ctx, arrondi, 27_397, 22_603, "Prime de 100 000, 100 jours sur 365")
    return True, "La prime acquise et le remboursement suivent les dates et les paiements, au jour près."


def reglages(ctx):
    if not _installe(ctx):
        return True, "Rien à signaler : le module n'est pas encore installé."
    champs = ["name", "regle_proportionnelle", "taux", "franchise", "plafond"]
    trouve = {
        g["name"]: (g["regle_proportionnelle"], g["taux"], g["franchise"], g["plafond"])
        for g in ctx.odoo.search_read("indemnite.garantie", [("name", "in", list(REGLAGES))], champs)
    }
    for nom, attendu in REGLAGES.items():
        if trouve.get(nom) != attendu:
            return False, f"Les réglages de « {nom} » ont changé : remettez les valeurs de data/exemples.xml."
    return True, "Les réglages de l'entreprise sont intacts."


CHECKS = [
    ("proportionnelle", "Règle proportionnelle", proportionnelle),
    ("taux-franchise", "Taux, franchise et arrondi", taux_franchise),
    ("plafond", "Plafond restant du contrat", plafond),
    ("couverture", "Dates de couverture", couverture),
    ("validation", "Une indemnité validée ne change plus", validation),
    ("prorata", "Prime acquise et remboursement", prorata),
    ("garde-reglages", "Réglages des garanties intacts", reglages),
]
