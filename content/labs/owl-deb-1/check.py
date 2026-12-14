"""Correcteur du lab owl-deb-1 (exécuté par l'API, hors du lab).

Niveau A : le correcteur lit les fichiers du module et l'état d'Odoo, il n'exécute pas le JavaScript dans un
navigateur. Il vérifie donc la structure d'un composant OWL qui fonctionne (état réactif, gabarit relié à une méthode,
enregistrement sous le bon nom, fichiers déclarés dans les assets), pas l'affichage final. L'apprenant, lui, voit le
résultat dans l'onglet « Odoo ». « garde-serveur » doit réussir avant comme après.
"""

import ast
import re

MODULE = "academy_owl"
SRC = "academy_owl/static/src/"
MANIFEST = "academy_owl/__manifest__.py"
BUNDLE = "web.assets_backend"


def _fichiers(ctx, extension):
    """[(chemin, contenu)] des fichiers du module dans static/src."""
    return [
        (path, ctx.files.read(path) or "")
        for path in ctx.files.paths()
        if path.startswith(SRC) and path.endswith(extension)
    ]


def _composants(ctx):
    return [(p, t) for p, t in _fichiers(ctx, ".js") if re.search(r"\bextends\s+Component\b", t)]


def _gabarits(ctx):
    return [(p, t) for p, t in _fichiers(ctx, ".xml") if "t-name=" in t]


def _motif(glob):
    """Traduit un motif d'assets d'Odoo (« ** » et « * ») en expression régulière."""
    out, i = "", 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif glob.startswith("**", i):
            out, i = out + ".*", i + 2
        elif glob[i] == "*":
            out, i = out + "[^/]*", i + 1
        else:
            out, i = out + re.escape(glob[i]), i + 1
    return re.compile(out + r"\Z")


def _assets(ctx):
    """(motifs, erreur) : les motifs déclarés pour web.assets_backend dans le manifeste."""
    texte = ctx.files.read(MANIFEST)
    if texte is None:
        return [], "Le manifeste __manifest__.py est introuvable."
    try:
        manifeste = ast.literal_eval(texte)
    except (SyntaxError, ValueError):
        return [], "Le manifeste n'est pas un dictionnaire Python valide."
    bundle = (manifeste.get("assets") or {}).get(BUNDLE)
    if not bundle:
        return [], "Le manifeste ne déclare aucun fichier dans les assets « web.assets_backend »."
    return [_motif(m) for m in bundle if isinstance(m, str)], None


def installe(ctx):
    rows = ctx.odoo.search_read("ir.module.module", [("name", "=", MODULE)], ["state"])
    if not rows or rows[0]["state"] != "installed":
        return False, "Le module academy_owl n'est pas installé : cliquez sur « Appliquer »."
    return True, "Le module academy_owl est installé."


def composant(ctx):
    trouves = _composants(ctx)
    if not trouves:
        return False, "Aucun composant : écrivez une classe qui hérite de Component dans static/src/."
    chemin, texte = trouves[0]
    if not re.search(r"import\s*\{[^}]*\bComponent\b[^}]*\}\s*from\s*[\"']@odoo/owl[\"']", texte):
        return False, f"{chemin} : importez Component depuis « @odoo/owl »."
    if not re.search(r"import\s*\{[^}]*\buseState\b[^}]*\}\s*from\s*[\"']@odoo/owl[\"']", texte):
        return False, f"{chemin} : importez useState depuis « @odoo/owl » pour garder le compteur."
    if not re.search(r"static\s+template\s*=\s*[\"'][\w.]+[\"']", texte):
        return False, f"{chemin} : déclarez le gabarit avec « static template = \"academy_owl.Compteur\" »."
    if not re.search(r"\buseState\(", texte):
        return False, f"{chemin} : créez l'état avec useState(...) dans setup()."
    if not re.search(r"state\.\w+\s*(\+\+|\+=|=(?!=))", texte):
        return False, f"{chemin} : aucune méthode ne modifie l'état (par exemple this.state.valeur++)."
    return True, "Le composant a un état réactif (useState) et une méthode qui le modifie."


def gabarit(ctx):
    composants = _composants(ctx)
    gabarits = _gabarits(ctx)
    if not composants or not gabarits:
        return False, "Il manque le composant ou son gabarit XML (balise t-name)."
    texte_js = composants[0][1]
    nom = re.search(r"static\s+template\s*=\s*[\"']([\w.]+)[\"']", texte_js)
    if not nom:
        return False, "Le composant ne déclare pas son gabarit (static template)."
    for _chemin, xml in gabarits:
        debut = re.search(rf"t-name=[\"']{re.escape(nom[1])}[\"']", xml)
        if debut is None:
            continue
        contenu = re.split(r"t-name=", xml[debut.end() :], maxsplit=1)[0]  # jusqu'au gabarit suivant du fichier
        if not re.search(r"t-(?:out|esc)=[\"'][^\"']*state\.\w+", contenu):
            return False, "Le gabarit n'affiche pas la valeur de l'état (par exemple t-out=\"state.valeur\")."
        clic = re.search(r"t-on-click=[\"']([^\"']+)[\"']", contenu)
        if not clic:
            return False, "Le gabarit n'a aucun bouton relié à une action (t-on-click)."
        cible = clic[1].strip()
        if re.fullmatch(r"\w+", cible):
            if not re.search(rf"\b{re.escape(cible)}\s*\(", texte_js):
                return False, f"t-on-click=\"{cible}\" : le composant n'a pas de méthode « {cible} »."
        elif "state" not in cible:
            return False, "Le t-on-click doit appeler une méthode du composant ou modifier l'état."
        return True, "Le gabarit affiche l'état et relie le bouton à une méthode du composant."
    return False, f"Aucun gabarit XML ne porte le nom « {nom[1]} » (celui du composant)."


def enregistrement(ctx):
    trouves = _composants(ctx)
    if not trouves:
        return False, "Aucun composant à enregistrer."
    chemin, texte = trouves[0]
    if not re.search(r"import\s*\{[^}]*\bregistry\b[^}]*\}\s*from\s*[\"']@web/core/registry[\"']", texte):
        return False, f"{chemin} : importez registry depuis « @web/core/registry »."
    ajout = re.search(r"registry\s*\.category\(\s*[\"']actions[\"']\s*\)\s*\.add\(\s*[\"']([^\"']+)[\"']\s*,\s*(\w+)", texte)
    if not ajout:
        return False, f"{chemin} : enregistrez le composant avec registry.category(\"actions\").add(\"nom\", Composant)."
    cle, classe = ajout[1], ajout[2]
    if not re.search(rf"\bclass\s+{re.escape(classe)}\b", texte):
        return False, f"{chemin} : « {classe} » n'est pas une classe définie dans ce fichier."
    actions = ctx.odoo.search_read("ir.actions.client", [("tag", "=", cle)], ["name"])
    if not actions:
        return False, (
            f"Le composant est enregistré sous « {cle} », mais l'action cliente du module utilise "
            "le nom « academy_owl.compteur » : les deux doivent être identiques."
        )
    return True, f"Le composant est enregistré sous « {cle} », le nom que l'action du menu appelle."


def assets(ctx):
    motifs, erreur = _assets(ctx)
    if erreur:
        return False, erreur
    for chemin, _ in _composants(ctx)[:1] + _gabarits(ctx)[:1]:
        if not any(m.match(chemin) for m in motifs):
            return False, f"Le fichier {chemin} n'est pas couvert par les assets du manifeste : Odoo ne le chargera pas."
    if not _composants(ctx) or not _gabarits(ctx):
        return False, "Il manque le composant ou son gabarit : rien à charger."
    return True, "Le composant et son gabarit sont déclarés dans web.assets_backend."


def garde_serveur(ctx):
    reponse = ctx.http.get("/web/login")
    return reponse.status_code == 200, "Odoo répond." if reponse.status_code == 200 else "Odoo ne répond plus."


CHECKS = [
    ("installe", "Le module est installé dans Odoo", installe),
    ("composant", "Composant OWL avec état réactif", composant),
    ("gabarit", "Gabarit XML relié au composant", gabarit),
    ("enregistrement", "Composant enregistré comme action", enregistrement),
    ("assets", "Fichiers déclarés dans le manifeste", assets),
    ("garde-serveur", "Odoo répond toujours", garde_serveur),
]
