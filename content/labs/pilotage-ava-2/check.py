"""Correcteur du lab pilotage-ava-2 (exécuté par l'API, hors du lab).

Pièges voulus dans les données :
- action 1 (remises) : efficace dans les deux zones ; 13,9 % puis 7,8 %. La moyenne simple des lignes donne 12,3 % ;
- action 2 (relances) : 96 commandes puis 102, mais 240 devis puis 255 : 40,0 % dans les deux cas, donc sans effet ;
- action 3 (second chauffeur) : 31,3 % puis 20,6 % de retards, mais 12,5 % à Abidjan et 50 % à l'intérieur, avant comme
  après. Le gros chantier de l'intérieur est fini : le mélange a changé, l'effet n'est pas démontré ;
- huit commandes de test au mois d'août, quatre commandes hors période, six devis encore ouverts, à écarter.
On ne note jamais le style.
"""

import html
import re
import unicodedata

PROJET = "Plan d'action - 3e trimestre 2026"
TAUX = {
    "Remise moyenne avant": 13.86,
    "Remise moyenne après": 7.79,
    "Taux de transformation avant": 40.0,
    "Taux de transformation après": 40.0,
    "Taux de retard avant": 31.25,
    "Taux de retard après": 20.59,
}
ZONES = {
    "Taux de retard Abidjan avant": 12.5,
    "Taux de retard Abidjan après": 12.5,
    "Taux de retard Intérieur avant": 50.0,
    "Taux de retard Intérieur après": 50.0,
}
GAIN = 3_770_555
COMMANDES = {"sale": 210, "cancel": 297, "draft": 6}
CONCLUSIONS = ("effet non demontre", "sans effet", "efficace")


def _norme(texte):
    """Minuscules, sans accents, espaces insécables remplacées."""
    texte = unicodedata.normalize("NFKD", (texte or "").replace("’", "'"))
    return "".join(c for c in texte if not unicodedata.combining(c)).lower()


def _lignes(corps):
    """Texte, une ligne par paragraphe, titre, puce ou ligne de tableau."""
    texte = re.sub(r"\s+", " ", corps or "")
    # Une cellule de tableau contient souvent un paragraphe : libellé et valeur doivent rester sur la même ligne.
    texte = re.sub(r"(?is)<t[dh]\b[^>]*>.*?</t[dh]>", lambda m: re.sub(r"<[^>]+>", " ", m.group()), texte)
    texte = re.sub(r"(?i)<br\s*/?>|</?(p|h[1-6]|li|ul|ol|tr|table|div|blockquote)\b[^>]*>", "\n", texte)
    texte = _norme(html.unescape(re.sub(r"<[^>]+>", "", texte)))
    propres = (re.sub(r"\s+", " ", x).strip(" -*•\ufeff\u200b") for x in texte.split("\n"))
    return [x for x in propres if x]


def _bilan(ctx):
    domaine = [("name", "=ilike", "bilan des actions%")]
    rows = ctx.odoo.search_read("knowledge.article", domaine, ["body"], order="id desc")
    return _lignes(rows[0]["body"]) if rows else None


def _valeur(lignes, libelle):
    """Ce qui suit un libellé placé en début de ligne ; une ligne « libellé : valeur » est préférée."""
    libelle = _norme(libelle)
    restes = [ligne[len(libelle):].strip() for ligne in lignes if ligne.startswith(libelle)]
    restes.sort(key=lambda reste: not reste.startswith(":"))
    return next((r.lstrip(" :.") for r in restes if r.lstrip(" :.")), "")


def _taux(lignes, libelle):
    trouve = re.search(r"\d+(?:[.,]\d+)?", _valeur(lignes, libelle))
    return float(trouve.group().replace(",", ".")) if trouve else None


def _controle_taux(lignes, attendus):
    """Message d'erreur sur le premier taux absent ou faux, sinon None."""
    for libelle, attendu in attendus.items():
        lu = _taux(lignes, libelle)
        if lu is None:
            return f"Ligne « {libelle} : … » introuvable, ou sans valeur."
        if abs(lu - attendu) > 0.2:
            return (f"« {libelle} » : valeur à revoir. Relisez la fiche de l'indicateur : période, cas à écarter, "
                    "et ce que l'on divise par quoi.")
    return None


def _taches(ctx, *domaine):
    return ctx.odoo.search_read(
        "project.task", [("project_id.name", "=", PROJET), *domaine],
        ["name", "state", "user_ids", "date_deadline", "description"], context={"active_test": False})


def _action(ctx, numero):
    rows = _taches(ctx, ("name", "=like", f"Action {numero} - %"))
    return rows[0] if rows else None


def mesures(ctx):
    lignes = _bilan(ctx)
    if lignes is None:
        return False, "Aucun article dont le titre commence par « Bilan des actions »."
    erreur = _controle_taux(lignes, TAUX)
    return (False, erreur) if erreur else (True, "Les trois indicateurs sont justes, avant et après.")


def zones(ctx):
    lignes = _bilan(ctx)
    if lignes is None:
        return False, "L'article de bilan n'existe pas encore."
    erreur = _controle_taux(lignes, ZONES)
    return (False, erreur) if erreur else (True, "Le taux de retard est juste dans chaque zone.")


def gain(ctx):
    lignes = _bilan(ctx)
    if lignes is None:
        return False, "L'article de bilan n'existe pas encore."
    nombres = [int("0" + re.sub(r"\D", "", re.sub(r"[.,]\d{1,2}(?!\d)", "", n)))
               for n in re.findall(r"\d[\d .,]*", _valeur(lignes, "Gain de remise"))]
    lu = next((n for n in nombres if n >= 1000), None)
    if lu is None:
        return False, "Ligne « Gain de remise : … » introuvable, ou sans montant en FCFA."
    if abs(lu - GAIN) > GAIN * 0.03:
        return False, "Le gain est à revoir : écart des deux taux, appliqué au total avant remise du 3e trimestre."
    return True, "Le gain de remise est juste."


def conclusions(ctx):
    lignes = _bilan(ctx)
    if lignes is None:
        return False, "L'article de bilan n'existe pas encore."
    lues = {}
    for numero in (1, 2, 3):
        texte = _valeur(lignes, f"Conclusion action {numero}")
        lues[numero] = next((c for c in CONCLUSIONS if texte.startswith(c)), None)
        if lues[numero] is None:
            return False, (f"« Conclusion action {numero} : » doit commencer par « efficace », « sans effet » ou "
                           "« effet non démontré ».")
    if lues[1] != "efficace":
        return False, "Action 1 : comparez la remise moyenne avant et après, dans chaque zone."
    if lues[2] != "sans effet":
        return False, "Action 2 : regardez le taux, pas le nombre de commandes."
    if lues[3] != "effet non demontre":
        return False, "Action 3 : votre conclusion ne tient pas compte de vos chiffres par zone et du journal."
    return True, "Les trois conclusions suivent les données."


def comite(ctx):
    rows = ctx.odoo.search_read(
        "calendar.event", [("name", "ilike", "comité de pilotage"), ("start", ">=", "2026-10-13 00:00:00"),
                           ("start", "<=", "2026-10-13 23:59:59")], ["partner_ids", "description"])
    if not rows:
        return False, "Aucune réunion « Comité de pilotage » le 13 octobre 2026 dans le calendrier."
    attendus = {"a.tanoh", "s.adou", "i.fofana", "n.kacou"}
    for reunion in rows:
        presents = {u["login"] for u in ctx.odoo.search_read(
            "res.users", [("partner_id", "in", reunion["partner_ids"])], ["login"])}
        if attendus <= presents and len(" ".join(_lignes(reunion["description"]))) >= 30:
            return True, "La réunion est prête, avec ses participants et son ordre du jour."
    return False, "Il manque un participant à la réunion, ou un ordre du jour dans sa description."


def actions(ctx):
    une, deux, trois = (_action(ctx, n) for n in (1, 2, 3))
    if not (une and deux and trois):
        return False, "Une des trois actions d'origine a disparu du projet."
    if une["state"] != "1_done":
        return False, "Action 1 : son état ne suit pas la règle du directeur."
    if deux["state"] != "1_canceled":
        return False, "Action 2 : son état ne suit pas la règle du directeur."
    if trois["state"] in ("1_done", "1_canceled"):
        return False, "Action 3 : son état ne suit pas la règle du directeur."
    if not trois["date_deadline"] or not "2026-10-13" < trois["date_deadline"][:10] <= "2026-12-31":
        return False, "Action 3 : fixez une nouvelle date limite, après le comité et avant la fin de l'année."
    return True, "Une action terminée, une annulée, une prolongée."


def decisions(ctx):
    taches = [t for t in _taches(ctx, ("tag_ids.name", "=", "Décision")) if not re.match(r"Action [123] - ", t["name"])]
    if len(taches) < 3:
        return False, f"{len(taches)} nouvelle(s) décision(s) enregistrée(s) sur trois au moins."
    for tache in taches:
        if len(tache["user_ids"]) != 1:
            return False, f"« {tache['name']} » : une décision a un seul responsable."
        if not tache["date_deadline"] or not "2026-10-13" < tache["date_deadline"][:10] <= "2026-12-31":
            return False, f"« {tache['name']} » : date limite absente, ou hors de la période demandée."
        if not re.search(r"indicateur\s*:\s*\S", "\n".join(_lignes(tache["description"]))):
            return False, f"« {tache['name']} » : la description n'a pas de ligne « Indicateur : »."
    textes = " ".join([_norme(t["name"]) + " " + " ".join(_lignes(t["description"])) for t in taches])
    if not re.search(r"devis|transformation", textes):
        return False, "Aucune décision ne remplace l'action annulée sur les devis."
    if not re.search(r"retard|livraison|chauffeur|zone", textes):
        return False, "Aucune décision ne dit comment mesurer autrement les retards de livraison."
    return True, f"{len(taches)} décisions suivies, avec responsable, date limite et indicateur."


def mise_a_jour(ctx):
    rows = ctx.odoo.search_read(
        "project.update", [("project_id.name", "=", PROJET), ("name", "=ilike", "comité de pilotage%")],
        ["date", "status", "description"], order="id desc")
    if not rows:
        return False, "Aucune mise à jour du projet dont le titre commence par « Comité de pilotage »."
    if rows[0]["date"] != "2026-10-13":
        return False, "La mise à jour doit porter la date du comité."
    if rows[0]["status"] not in ("at_risk", "off_track"):
        return False, "Le statut ne correspond pas à vos conclusions : le plan continue, mais tout n'a pas marché."
    texte = " ".join(_lignes(rows[0]["description"]))
    motifs = (r"action 1|remise", r"action 2|relance|devis", r"action 3|chauffeur|retard")
    if not all(re.search(m, texte) for m in motifs):
        return False, "Le résumé de la mise à jour doit parler des trois actions."
    return True, "Le comité est résumé, avec un statut honnête."


def garde_ventes(ctx):
    for etat, nombre in COMMANDES.items():
        if ctx.odoo.search_count("sale.order", [("state", "=", etat)]) != nombre:
            return False, "Un devis ou une commande a été ajouté, supprimé ou changé d'état : ce sont vos preuves."
    retards = ctx.odoo.search_count("sale.order", [("tag_ids.name", "=", "Livrée en retard")])
    if retards != 59:
        return False, "Les étiquettes « Livrée en retard » ont été modifiées."
    return True, "Les devis et les commandes sont intacts."


CHECKS = [
    ("mesures", "Trois indicateurs, avant et après", mesures),
    ("zones", "Taux de retard par zone", zones),
    ("gain", "Gain de remise en FCFA", gain),
    ("conclusions", "Conclusion de chaque action", conclusions),
    ("comite", "Réunion du comité préparée", comite),
    ("actions", "État des trois actions", actions),
    ("decisions", "Décisions enregistrées et suivies", decisions),
    ("mise-a-jour", "Mise à jour du projet", mise_a_jour),
    ("garde-ventes", "Devis et commandes intacts", garde_ventes),
]
