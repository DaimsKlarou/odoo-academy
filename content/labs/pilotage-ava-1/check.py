"""Correcteur du lab pilotage-ava-1 (exécuté par l'API, hors du lab).

Pièges voulus dans le dossier : montants hors taxes contre enveloppe toutes taxes comprises ; réserve de 10 % ; budget,
date et priorités de la présidente et du comptable contredits par le procès-verbal ; formation dite inutile.
Calcul : B01 à B06 = 10 100 000, licences 1 900 000, paie 1 600 000, soit 13 600 000 HT et 16 048 000 TTC. Enveloppe
18 000 000 - réserve 1 800 000 = 16 200 000 ; reste 152 000. La boutique en ligne ne passe plus.
Planning : 3 mai 2027 + 14 semaines + 2 pour la paie = 23 août (vendredi 20 accepté), puis deux semaines, avant le
30 septembre. On ne note jamais le style : seulement les chiffres, les dates, les titres présents et la cohérence.
"""

import html
import re
import unicodedata
from datetime import date

DEDANS = {"B01", "B02", "B03", "B04", "B05", "B06", "B07"}
DEHORS = {"B08", "B09", "B10"}
PROJET = "Projet Odoo - Les Trois Semences"
TITRES = ("besoin", "objectif", "perimetre", "hors perimetre", "budget", "planning", "risque", "role")
MOIS = ("janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre", "octobre", "novembre",
        "decembre")
RECETTE_MIN, LIMITE = date(2027, 8, 20), date(2027, 9, 30)


def _norme(texte):
    """Minuscules, sans accents, espaces insécables remplacées."""
    texte = unicodedata.normalize("NFKD", (texte or "").replace("’", "'"))
    return "".join(c for c in texte if not unicodedata.combining(c)).lower()


def _lignes(corps):
    """Texte de l'article, une ligne par paragraphe, titre, puce ou ligne de tableau."""
    texte = re.sub(r"\s+", " ", corps or "")
    # Une cellule de tableau contient souvent un paragraphe : libellé et valeur doivent rester sur la même ligne.
    texte = re.sub(r"(?is)<t[dh]\b[^>]*>.*?</t[dh]>", lambda m: re.sub(r"<[^>]+>", " ", m.group()), texte)
    texte = re.sub(r"(?i)<br\s*/?>|</?(p|h[1-6]|li|ul|ol|tr|table|div|blockquote)\b[^>]*>", "\n", texte)
    texte = _norme(html.unescape(re.sub(r"<[^>]+>", "", texte)))
    propres = (re.sub(r"\s+", " ", x).strip(" -*•\ufeff\u200b") for x in texte.split("\n"))
    return [x for x in propres if x]


def _note(ctx):
    """Lignes de la note de cadrage (la plus récente si l'apprenant en a écrit plusieurs)."""
    domaine = [("name", "=ilike", "note de cadrage%")]
    rows = ctx.odoo.search_read("knowledge.article", domaine, ["body"], order="id desc")
    return _lignes(rows[0]["body"]) if rows else None


def _valeur(lignes, libelle):
    """Ce qui suit un libellé placé en début de ligne ; une ligne « libellé : valeur » est préférée."""
    restes = [ligne[len(libelle):].strip() for ligne in lignes if ligne.startswith(libelle)]
    restes.sort(key=lambda reste: not reste.startswith(":"))
    return next((r.lstrip(" :.") for r in restes if r.lstrip(" :.")), "")


def _montant(texte):
    """Premier nombre d'au moins 1 000 : « 10 % de l'enveloppe, soit 1 800 000 FCFA » est accepté."""
    for nombre in re.findall(r"\d[\d .,]*", texte):
        entier = int("0" + re.sub(r"\D", "", re.sub(r"[.,]\d{1,2}(?!\d)", "", nombre)))
        if entier >= 1000:
            return entier
    return None


def _date(texte):
    trouve = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", texte)
    if trouve:
        annee, mois, jour = map(int, trouve.groups())
    elif trouve := re.search(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", texte):
        jour, mois, annee = map(int, trouve.groups())
    elif trouve := re.search(rf"(\d{{1,2}})(?:er)? ({'|'.join(MOIS)}) (\d{{4}})", texte):
        jour, mois, annee = int(trouve[1]), MOIS.index(trouve[2]) + 1, int(trouve[3])
    else:
        return None
    try:
        return date(annee, mois, jour)
    except ValueError:
        return None


def _sections(lignes):
    """Contenu de chaque partie : un titre est une ligne courte, ou suivie de deux-points, qui commence par son nom."""
    parties, courante = {}, None
    for ligne in lignes:
        sans_numero = re.sub(r"^\d+\s*[.)-]?\s*", "", ligne)
        titre = next((t for t in TITRES if re.match(rf"{t}s?\b", sans_numero)), None)
        if titre and (len(sans_numero) <= 45 or re.match(r"[^:]{0,45}:", sans_numero)):
            courante = titre
            parties.setdefault(courante, "")
            if ":" in sans_numero:
                parties[courante] += " " + sans_numero.split(":", 1)[1]
        elif courante:
            parties[courante] += " " + ligne
    return parties


def _projet(ctx):
    return ctx.odoo.search_read("project.project", [("name", "=", PROJET)], ["date"])[0]


def _taches(ctx, etiquette=None):
    domaine = [("project_id.name", "=", PROJET)]
    if etiquette:
        domaine.append(("tag_ids.name", "=", etiquette))
    champs = ["name", "user_ids", "date_deadline", "description"]
    return ctx.odoo.search_read("project.task", domaine, champs, context={"active_test": False})


def perimetre(ctx):
    dedans = {t["name"][:3] for t in _taches(ctx, "Dans le périmètre")}
    dehors = {t["name"][:3] for t in _taches(ctx, "Hors périmètre")}
    besoins = DEDANS | DEHORS
    dedans, dehors = dedans & besoins, dehors & besoins
    if dedans & dehors:
        return False, "Un besoin porte les deux étiquettes à la fois."
    if dedans | dehors != besoins:
        return False, f"{len(besoins - dedans - dehors)} besoin(s) sans étiquette de périmètre."
    if {"B01", "B02", "B03", "B04", "B05", "B06"} - dedans:
        return False, "Un besoin que le conseil juge indispensable est écarté : relisez la décision n° 3."
    if dedans != DEDANS:
        return False, ("Le périmètre ne correspond pas à l'enveloppe. Comparez des montants de même nature (toutes "
                       "taxes comprises), gardez la réserve et suivez l'ordre du conseil.")
    return True, "Sept besoins retenus, trois reportés : le périmètre tient dans l'enveloppe."


def planning(ctx):
    fin = _projet(ctx)["date"]
    if not fin:
        return False, "Le projet n'a pas de date de fin."
    fin = date.fromisoformat(fin)
    jalons = ctx.odoo.search_read("project.milestone", [("project_id.name", "=", PROJET)], ["name", "deadline"])
    dates = {_norme(j["name"]).strip(): j["deadline"] for j in jalons}
    recette, production = dates.get("fin de recette"), dates.get("mise en production")
    if not recette or not production:
        return False, "Il faut deux jalons datés : « Fin de recette » et « Mise en production »."
    recette, production = date.fromisoformat(recette), date.fromisoformat(production)
    if production != fin:
        return False, "Le jalon « Mise en production » et la date de fin du projet sont différents."
    if production > LIMITE:
        return False, "À cette date de mise en production, une contrainte du dossier n'est plus respectée."
    if recette < RECETTE_MIN:
        return False, "La recette finit trop tôt : recomptez les semaines, avec tous les besoins retenus."
    if (production - recette).days < 14:
        return False, "Le conseil exige au moins deux semaines entre la fin de la recette et la mise en production."
    return True, f"Recette le {recette:%d/%m/%Y}, mise en production le {production:%d/%m/%Y} : tout est respecté."


def risques(ctx):
    taches = _taches(ctx, "Risque")
    if len(taches) < 4:
        return False, f"{len(taches)} tâche(s) étiquetée(s) « Risque » sur quatre au moins."
    fin = _projet(ctx)["date"]
    for tache in taches:
        if not tache["user_ids"]:
            return False, f"Le risque « {tache['name']} » n'a pas de responsable."
        if not tache["date_deadline"]:
            return False, f"Le risque « {tache['name']} » n'a pas de date limite."
        if fin and tache["date_deadline"][:10] >= fin:
            return False, f"Risque « {tache['name']} » : sa date limite doit précéder la mise en production."
        if len(" ".join(_lignes(tache["description"]))) < 20:
            return False, f"Le risque « {tache['name']} » n'a pas de parade écrite dans sa description."
    textes = " ".join([_norme(t["name"]) + " " + " ".join(_lignes(t["description"])) for t in taches])
    themes = {
        "le réseau du magasin n° 2": r"reseau|connexion|internet|coupure|hors ligne",
        "la qualité du fichier des planteurs": r"doublon|double|fichier|fiches|1 ?240|reprise",
        "la subvention ou la grande récolte": r"subvention|bailleur|recolte|30 septembre|30/09",
    }
    for theme, motif in themes.items():
        if not re.search(motif, textes):
            return False, f"Un risque majeur des entretiens manque : {theme}."
    return True, f"{len(taches)} risques suivis, avec responsable, échéance et parade."


def note(ctx):
    lignes = _note(ctx)
    if lignes is None:
        return False, "Aucun article dont le titre commence par « Note de cadrage »."
    parties = _sections(lignes)
    manquants = [t for t in TITRES if len(parties.get(t, "").strip()) < 10]
    if manquants:
        return False, f"Partie absente ou vide : {', '.join(manquants)}."
    objectif = parties["objectif"]
    if not re.search(r"\b5 ?j", objectif) or not re.search(r"\b15\b", objectif):
        return False, "L'objectif doit être mesurable : la valeur d'aujourd'hui et la valeur visée par le conseil."
    dehors = parties["hors perimetre"]
    if not all(re.search(m, dehors) for m in (r"mobile", r"boutique|en ligne", r"balance")):
        return False, "La partie « Hors périmètre » doit nommer chacun des besoins reportés."
    if not re.search(r"\bpaie\b", parties["perimetre"]) or not re.search(r"formation", parties["perimetre"]):
        return False, "La partie « Périmètre » ne nomme pas tous les besoins retenus dans le projet."
    noms = [n for n in ("bamba", "assale", "gnagne", "coulibaly") if n in parties["role"]]
    if len(noms) < 2:
        return False, "La partie « Rôles » doit nommer les personnes de la coopérative et leur rôle."
    return True, "Les huit parties sont présentes et cohérentes avec la décision du conseil."


def budget(ctx):
    lignes = _note(ctx)
    if lignes is None:
        return False, "La note de cadrage n'existe pas encore."
    attendus = (
        ("Enveloppe votée TTC", 18_000_000, "le procès-verbal l'emporte sur les entretiens."),
        ("Réserve", 1_800_000, "elle se calcule sur l'enveloppe."),
        ("Budget du projet TTC", 16_048_000, "besoins retenus, plus les frais obligatoires, plus la TVA."),
        ("Reste disponible", 152_000, "enveloppe, moins la réserve, moins le budget du projet."),
    )
    for libelle, montant, aide in attendus:
        lu = _montant(_valeur(lignes, _norme(libelle)))
        if lu is None:
            return False, f"Ligne « {libelle} : … » introuvable, ou sans montant."
        if abs(lu - montant) > 1000:
            return False, f"« {libelle} » : montant à revoir, {aide}"
    return True, "Budget de 16 048 000 FCFA TTC : il tient dans l'enveloppe, réserve comprise."


def dates_note(ctx):
    lignes = _note(ctx)
    if lignes is None:
        return False, "La note de cadrage n'existe pas encore."
    jalons = ctx.odoo.search_read("project.milestone", [("project_id.name", "=", PROJET)], ["name", "deadline"])
    dates = {_norme(j["name"]).strip(): j["deadline"] for j in jalons if j["deadline"]}
    for libelle in ("Fin de recette", "Mise en production"):
        lue = _date(_valeur(lignes, _norme(libelle)))
        if lue is None:
            return False, f"Ligne « {libelle} : … » introuvable, ou sans date complète (jour, mois, année)."
        if dates.get(_norme(libelle)) != lue.isoformat():
            return False, f"« {libelle} » : la note et le jalon du projet donnent deux dates différentes."
    if "gnagne" not in _valeur(lignes, "proprietaire des donnees planteurs"):
        return False, "« Propriétaire des données planteurs » : ce n'est pas la personne désignée par le conseil."
    return True, "La note et le projet donnent les mêmes dates, et les données ont un propriétaire."


def acces(ctx):
    domaine = [("name", "=", "Liste des planteurs")]
    rows = ctx.odoo.search_read("knowledge.article", domaine, ["inherited_permission"])
    if not rows:
        return False, "L'article « Liste des planteurs » a disparu."
    if rows[0]["inherited_permission"] != "none":
        return False, "Tous les salariés peuvent encore ouvrir la liste des planteurs."
    membres = ctx.odoo.search_read(
        "knowledge.article.member", [("article_id", "=", rows[0]["id"])], ["partner_id", "permission"])
    droits = {_norme(m["partner_id"][1]).split(",")[-1].strip(): m["permission"] for m in membres}
    if droits.get("estelle gnagne") != "write":
        return False, "La propriétaire des données doit pouvoir modifier la liste."
    if droits.get("rokia bamba") not in ("read", "write"):
        return False, "La présidente doit pouvoir lire la liste."
    if any(droits.get(nom, "none") != "none" for nom in ("firmin assale", "lassina coulibaly")):
        return False, "Un salarié non désigné par le conseil a encore accès à la liste."
    return True, "La liste n'est ouverte qu'aux personnes désignées par le conseil."


def garde_dossier(ctx):
    articles = ctx.odoo.search_read(
        "knowledge.article", [("parent_id.name", "=", "Dossier de cadrage")], ["name", "body"])
    textes = _norme(" ".join(html.unescape(a["body"] or "") for a in articles if a["name"][:2] in
                             ("1.", "2.", "3.", "4.", "5.", "6.")))
    reperes = ("25 millions", "1er janvier 2028", "1 240 lignes", "magasin n", "1 900 000", "18 000 000", "3 mai 2027")
    if any(r not in textes for r in reperes):
        return False, "Un document du dossier a été modifié ou supprimé : c'est la source de votre note."
    return True, "Les documents du dossier sont intacts."


def garde_besoins(ctx):
    codes = [t["name"][:3] for t in _taches(ctx) if re.match(r"B\d\d - ", t["name"])]
    if set(codes) != DEDANS | DEHORS:
        return False, "Un besoin a été supprimé ou renommé."
    return True, "Les dix besoins sont toujours là."


CHECKS = [
    ("perimetre", "Dix besoins classés selon le conseil et l'enveloppe", perimetre),
    ("planning", "Dates du projet et des deux jalons", planning),
    ("risques", "Risques suivis dans le projet", risques),
    ("note", "Note de cadrage complète et cohérente", note),
    ("budget", "Budget toutes taxes comprises", budget),
    ("dates-note", "Note et projet concordants", dates_note),
    ("acces", "Accès à la liste des planteurs", acces),
    ("garde-dossier", "Documents du dossier intacts", garde_dossier),
    ("garde-besoins", "Besoins conservés", garde_besoins),
]
