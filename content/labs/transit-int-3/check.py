"""Correcteur du lab transit-int-3 (exécuté par l'API, hors du lab).

Le correcteur observe le résultat, pas le code : il crée sa compagnie et ses grilles (en administrateur), puis ses
conteneurs avec les droits de Yao, clique sur « Calculer » ou « Facturer » et lit les montants. Tout porte un nom qui
débute par « CTRL » et disparaît après chaque contrôle. Des tarifs écrits en dur échouent.
"""

from app.labs.odoo_client import OdooError

MODULE = "frais_conteneur"
YAO = "yao.dossiers"
PORT = ["jours_port", "jours_port_factures", "surestaries"]
DEHORS = ["jours_dehors", "jours_dehors_factures", "detention"]
LIMITES = ["limite_sortie", "limite_retour"]
# Réglages de l'entreprise : (type, frais, date d'effet) -> (franchise, paliers).
REGLAGES = {
    ("20", "surestaries", "2027-01-01"): (7, [(1, 10_000), (8, 20_000), (15, 35_000)]),
    ("20", "detention", "2027-01-01"): (5, [(1, 8_000), (11, 15_000)]),
    ("40", "surestaries", "2027-01-01"): (7, [(1, 18_000), (8, 36_000), (15, 60_000)]),
    ("40", "detention", "2027-01-01"): (5, [(1, 14_000), (11, 26_000)]),
    ("20", "surestaries", "2027-04-01"): (5, [(1, 12_000), (6, 25_000)]),
}
# Un message qui contient un de ces mots vient de Python, pas d'une personne.
ERREURS_PYTHON = ("Traceback", "object", "singleton", "NoneType", "operand", "not supported", "attribute")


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
    for modele in ("frais.conteneur", "frais.grille", "res.partner"):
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


def _compagnie(ctx, nom="CTRL compagnie"):
    return ctx.odoo.call("res.partner", "create", vals_list=[{"name": nom, "is_company": True}])[0]


def _grille(ctx, compagnie, nature, franchise, paliers, debut="2028-01-01", type_conteneur="20"):
    valeurs = {
        "name": f"CTRL {nature}",
        "compagnie_id": compagnie,
        "type_conteneur": type_conteneur,
        "nature": nature,
        "date_debut": debut,
        "jours_franchise": franchise,
        "palier_ids": [(0, 0, {"a_partir_de": rang, "tarif_jour": tarif}) for rang, tarif in paliers],
    }
    return ctx.odoo.call("frais.grille", "create", vals_list=[valeurs])[0]


def _cree(ctx, compagnie, arrivee=False, sortie=False, retour=False, arrete="2028-12-31", type_conteneur="20"):
    valeurs = {
        "name": "CTRL conteneur",
        "compagnie_id": compagnie,
        "type_conteneur": type_conteneur,
        "date_dechargement": arrivee,
        "date_sortie": sortie,
        "date_retour": retour,
        "arrete_au": arrete,
    }
    return ctx.as_user(YAO).call("frais.conteneur", "create", vals_list=[valeurs])[0]


def _calcule(ctx, *idents):
    ctx.as_user(YAO).call("frais.conteneur", "action_calculer", ids=list(idents))


def _lit(ctx, ident):
    champs = [*PORT, *DEHORS, *LIMITES, "total", "etat"]
    return ctx.odoo.search_read("frais.conteneur", [("id", "=", ident)], champs)[0]


def _resultat(ctx, *args, **kwargs):
    ident = _cree(ctx, *args, **kwargs)
    _calcule(ctx, ident)
    return _lit(ctx, ident)


def _verifie(lu, champs, attendu, texte):
    """Compare jours, jours facturés et montant ; dit lequel est faux, sans donner la valeur attendue."""
    noms = ("le nombre de jours", "le nombre de jours facturés", "le montant")
    for champ, nom, valeur in zip(champs, noms, attendu, strict=True):
        if not _egal(lu[champ], valeur):
            raise _Echec(f"{texte} : {nom} affiche {_fr(lu[champ])}, ce n'est pas exact.")


@_controle
def surestaries(ctx):
    compagnie = _compagnie(ctx)
    _grille(ctx, compagnie, "surestaries", 4, [(1, 9_000)])
    _grille(ctx, compagnie, "detention", 30, [(1, 1_000)])
    cas = (
        ("2028-02-03", "2028-02-12", (10, 6, 54_000), "Déchargé le 3 février 2028, sorti le 12, franchise 4 jours"),
        ("2028-02-25", "2028-03-02", (7, 3, 27_000), "Déchargé le 25 février 2028, sorti le 2 mars (année bissextile)"),
        ("2028-02-03", "2028-02-06", (4, 0, 0), "Sorti le dernier jour de la franchise"),
        ("2028-02-03", "2028-02-04", (2, 0, 0), "Sorti avant la fin de la franchise"),
        ("2028-02-03", "2028-02-03", (1, 0, 0), "Déchargé et sorti le même jour"),
    )
    for arrivee, sortie, attendu, texte in cas:
        lu = _resultat(ctx, compagnie, arrivee, sortie, sortie)
        _verifie(lu, PORT, attendu, f"Surestaries. {texte}")
    return True, "Les jours au port sont comptés du déchargement à la sortie, franchise déduite."


@_controle
def detention(ctx):
    compagnie = _compagnie(ctx)
    _grille(ctx, compagnie, "surestaries", 30, [(1, 50_000)])
    _grille(ctx, compagnie, "detention", 3, [(1, 6_000)])
    cas = (
        ("2028-02-12", "2028-02-20", (8, 5, 30_000), "Sorti le 12 février 2028, rendu le 20, franchise 3 jours"),
        ("2028-02-12", "2028-02-15", (3, 0, 0), "Rendu le dernier jour de la franchise"),
        ("2028-02-12", "2028-02-12", (0, 0, 0), "Rendu le jour même de la sortie"),
    )
    for sortie, retour, attendu, texte in cas:
        lu = _resultat(ctx, compagnie, "2028-02-10", sortie, retour)
        _verifie(lu, DEHORS, attendu, f"Détention. {texte}")
        if not _egal(lu["surestaries"], 0):
            return False, "Trois jours au port pour 30 de franchise : les surestaries doivent rester à 0."
    return True, "La détention part du lendemain de la sortie, avec sa propre franchise et son propre tarif."


@_controle
def paliers(ctx):
    compagnie = _compagnie(ctx)
    # Les paliers sont créés dans le désordre : leur ordre de saisie ne doit rien changer.
    _grille(ctx, compagnie, "surestaries", 2, [(9, 30_000), (1, 5_000), (4, 12_000)])
    _grille(ctx, compagnie, "detention", 1, [(3, 7_000), (1, 2_000)])
    cas = (
        ("2028-05-05", (5, 3, 15_000), "3 jours facturés, tous dans le premier palier"),
        ("2028-05-06", (6, 4, 27_000), "4 jours facturés, premier jour du deuxième palier"),
        ("2028-05-10", (10, 8, 75_000), "8 jours facturés, dernier jour du deuxième palier"),
        ("2028-05-13", (13, 11, 165_000), "11 jours facturés, trois paliers"),
    )
    for sortie, attendu, texte in cas:
        lu = _resultat(ctx, compagnie, "2028-05-01", sortie, sortie)
        _verifie(lu, PORT, attendu, f"Paliers à partir de 1, 4 et 9, franchise de 2 jours. {texte}")
    lu = _resultat(ctx, compagnie, "2028-05-01", "2028-05-02", "2028-05-08")
    _verifie(lu, DEHORS, (6, 5, 25_000), "Détention, paliers à partir de 1 et 3, franchise de 1 jour")
    if not _egal(lu["total"], lu["surestaries"] + lu["detention"]):
        return False, "Le total n'est plus la somme des surestaries et de la détention."
    return True, "Chaque jour facturé est payé au tarif de son palier, quel que soit l'ordre de saisie."


@_controle
def grille_datee(ctx):
    compagnie, autre = _compagnie(ctx), _compagnie(ctx, "CTRL autre compagnie")
    _grille(ctx, compagnie, "surestaries", 2, [(1, 4_000)], debut="2028-01-01")
    _grille(ctx, compagnie, "surestaries", 1, [(1, 6_000)], debut="2028-06-01")
    _grille(ctx, compagnie, "surestaries", 0, [(1, 9_000)], debut="2028-01-01", type_conteneur="40")
    _grille(ctx, autre, "surestaries", 3, [(1, 1_000)], debut="2028-05-15")
    for jour in ("2028-01-01", "2028-06-01"):
        _grille(ctx, compagnie, "detention", 0, [(1, 500 if jour < "2028-06" else 800)], debut=jour)
    cas = (
        (compagnie, "20", "2028-05-31", "2028-06-09", (10, 8, 32_000), "Déchargé la veille d'une nouvelle grille"),
        (compagnie, "20", "2028-06-01", "2028-06-10", (10, 9, 54_000), "Déchargé le jour d'une nouvelle grille"),
        (compagnie, "40", "2028-06-05", "2028-06-06", (2, 2, 18_000), "Conteneur de 40 pieds"),
        (autre, "20", "2028-06-01", "2028-06-10", (10, 7, 7_000), "Autre compagnie"),
    )
    for societe, taille, arrivee, sortie, attendu, texte in cas:
        # Une détention sans jour à compter ne demande aucune grille.
        lu = _resultat(ctx, societe, arrivee, sortie, sortie, type_conteneur=taille)
        _verifie(lu, PORT, attendu, texte)
    lu = _resultat(ctx, compagnie, "2028-05-31", "2028-05-31", "2028-06-02")
    _verifie(lu, DEHORS, (2, 2, 1_600), "Sorti le 31 mai, nouvelle grille de détention au 1er juin")
    return True, "La grille est celle de la compagnie, du type et du frais, en vigueur au jour 1."


@_controle
def sans_grille(ctx):
    compagnie, incomplete = _compagnie(ctx), _compagnie(ctx, "CTRL sans détention")
    _grille(ctx, compagnie, "surestaries", 5, [(1, 4_000)], debut="2028-03-01")
    _grille(ctx, incomplete, "surestaries", 5, [(1, 4_000)], debut="2028-01-01")
    lu = _resultat(ctx, compagnie, "2028-03-01", arrete="2028-03-08")
    _verifie(lu, PORT, (8, 3, 12_000), "Déchargé le jour où la grille commence")
    cas = (
        (compagnie, "2028-02-20", False, "Déchargé avant le début de toute grille"),
        (incomplete, "2028-02-20", "2028-02-22", "Sorti du port chez une compagnie sans grille de détention"),
    )
    for societe, arrivee, sortie, texte in cas:
        ident = _cree(ctx, societe, arrivee, sortie, arrete="2028-02-28")
        try:
            _calcule(ctx, ident)
        except OdooError as exc:
            if any(mot in exc.message for mot in ERREURS_PYTHON):
                return False, f"{texte} : le calcul s'arrête sur une erreur de programme, pas sur un message clair."
            continue
        return False, f"{texte} : le calcul est accepté. L'agent croira que rien n'est dû."
    return True, "Sans grille en vigueur, le calcul est refusé au lieu d'afficher zéro."


@_controle
def en_cours(ctx):
    compagnie = _compagnie(ctx)
    _grille(ctx, compagnie, "surestaries", 3, [(1, 10_000)])
    _grille(ctx, compagnie, "detention", 2, [(1, 4_000)])
    lu = _resultat(ctx, compagnie, "2028-07-01", arrete="2028-07-08")
    _verifie(lu, PORT, (8, 5, 50_000), "Encore au port, arrêté au 8 juillet")
    _verifie(lu, DEHORS, (0, 0, 0), "Encore au port : la détention")
    lu = _resultat(ctx, compagnie, "2028-07-01", "2028-07-05", arrete="2028-07-12")
    _verifie(lu, PORT, (5, 2, 20_000), "Sorti le 5 juillet, arrêté au 12 : les surestaries")
    _verifie(lu, DEHORS, (7, 5, 20_000), "Sorti le 5 juillet, pas encore rendu, arrêté au 12 : la détention")
    lu = _resultat(ctx, compagnie, "2028-07-01", "2028-07-05", "2028-07-09", arrete="2028-07-03")
    _verifie(lu, PORT, (5, 2, 20_000), "Les dates réelles sont connues, « Arrêté au » plus ancien : les surestaries")
    _verifie(lu, DEHORS, (4, 2, 8_000), "Les dates réelles sont connues, « Arrêté au » plus ancien : la détention")
    lu = _resultat(ctx, compagnie, arrete="2028-07-03")
    _verifie(lu, PORT, (0, 0, 0), "Pas encore déchargé")
    _verifie(lu, DEHORS, (0, 0, 0), "Pas encore déchargé : la détention")
    lu = _resultat(ctx, compagnie, "2028-07-10", arrete="2028-07-03")
    _verifie(lu, PORT, (0, 0, 0), "« Arrêté au » avant le déchargement")
    return True, "Le calcul s'arrête à la date réelle, ou à la date d'arrêté tant qu'elle manque."


@_controle
def limites(ctx):
    compagnie = _compagnie(ctx)
    _grille(ctx, compagnie, "surestaries", 6, [(1, 10_000)])
    _grille(ctx, compagnie, "detention", 4, [(1, 4_000)])
    lu = _resultat(ctx, compagnie, "2028-02-26", arrete="2028-02-27")
    if lu["limite_sortie"] != "2028-03-02":
        return False, "Déchargé le 26 février 2028, 6 jours de franchise : le dernier jour sans frais au port est faux."
    if lu["limite_retour"]:
        return False, "Le conteneur est encore au port : aucune date limite de retour ne peut être annoncée."
    lu = _resultat(ctx, compagnie, "2028-02-26", "2028-03-10", arrete="2028-03-20")
    if lu["limite_sortie"] != "2028-03-02":
        return False, "La date limite au port ne doit pas dépendre de la date de sortie."
    if lu["limite_retour"] != "2028-03-14":
        return False, "Sorti le 10 mars, 4 jours de franchise : le dernier jour sans frais pour le vide est faux."
    return True, "Les deux dates limites à annoncer au client sont justes."


@_controle
def facture(ctx):
    compagnie = _compagnie(ctx)
    grille = _grille(ctx, compagnie, "surestaries", 2, [(1, 10_000)])
    _grille(ctx, compagnie, "detention", 9, [(1, 1_000)])
    fige = _cree(ctx, compagnie, "2028-08-01", "2028-08-07", "2028-08-08")
    ouvert = _cree(ctx, compagnie, "2028-08-01", "2028-08-07", "2028-08-08")
    ctx.as_user(YAO).call("frais.conteneur", "action_facturer", ids=[fige])
    _verifie(_lit(ctx, fige), PORT, (7, 5, 50_000), "Conteneur facturé")
    ctx.odoo.call("frais.grille", "write", ids=[grille], vals={"jours_franchise": 4})
    # Les deux conteneurs sont recalculés ensemble, comme depuis une liste.
    _calcule(ctx, fige, ouvert)
    _verifie(_lit(ctx, ouvert), PORT, (7, 3, 30_000), "La franchise passe de 2 à 4 jours, conteneur encore ouvert")
    lu = _lit(ctx, fige)
    if not _egal(lu["surestaries"], 50_000) or lu["jours_port_factures"] != 5:
        return False, "Un conteneur facturé a changé après un nouveau calcul : son montant était déjà annoncé."
    return True, "Un conteneur facturé ne bouge plus, un conteneur ouvert suit la grille."


def reglages(ctx):
    if not _installe(ctx):
        return True, "Rien à signaler : le module n'est pas encore installé."
    champs = ["type_conteneur", "nature", "date_debut", "jours_franchise"]
    domaine = [("compagnie_id.name", "=", "Compagnie des Trois Caps")]
    trouve = {}
    for g in ctx.odoo.search_read("frais.grille", domaine, champs):
        lignes = ctx.odoo.search_read("frais.palier", [("grille_id", "=", g["id"])], ["a_partir_de", "tarif_jour"])
        paliers_lus = sorted((p["a_partir_de"], p["tarif_jour"]) for p in lignes)
        trouve[g["type_conteneur"], g["nature"], g["date_debut"]] = (g["jours_franchise"], paliers_lus)
    if any(trouve.get(cle) != attendu for cle, attendu in REGLAGES.items()):
        return False, "Une grille de la Compagnie des Trois Caps a changé : remettez les valeurs de data/exemples.xml."
    return True, "Les grilles de l'entreprise sont intactes."


CHECKS = [
    ("surestaries", "Jours et surestaries au port", surestaries),
    ("detention", "Jours et détention hors du port", detention),
    ("paliers", "Paliers progressifs", paliers),
    ("grille-datee", "Grille en vigueur au jour 1", grille_datee),
    ("sans-grille", "Pas de grille, pas de calcul", sans_grille),
    ("en-cours", "Conteneur encore au port ou encore dehors", en_cours),
    ("limites", "Dates limites à annoncer", limites),
    ("facture", "Un conteneur facturé ne change plus", facture),
    ("garde-grilles", "Grilles de l'entreprise intactes", reglages),
]
