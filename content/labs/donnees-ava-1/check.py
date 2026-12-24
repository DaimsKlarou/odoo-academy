"""Correcteur du lab donnees-ava-1 (exécuté par l'API, hors du lab).

Le correcteur observe le résultat, pas le code : il appelle `prendre_photos` pour le 31 octobre et le 30 novembre 2026,
compare avec les valeurs du jeu de données, puis crée sa propre facture à Bouaké en février 2027 et la modifie à chaque
correction. Des valeurs écrites en dur échouent.

Pièges du jeu de données (seed.py) : paiements reçus après la date, coût des articles révisé en novembre puis en
décembre, sorties de stock en décembre, avance d'un client non imputée (Abidjan, écart de 2 500 000 en octobre et en
novembre), variation de stock oubliée (Bouaké, novembre), écriture manuelle sur le compte clients (Conakry, novembre),
taux du franc guinéen différent chaque mois, valeur d'un article additionnée sur toutes les sociétés autorisées.
"""

from app.labs.odoo_client import OdooError

MODULE = "photo_mensuelle"
OCT, NOV = "2026-10-31", "2026-11-30"
JANV, FEV, MARS = "2027-01-31", "2027-02-28", "2027-03-31"
ABJ, BKE, CKY = "Comoé Négoce Abidjan", "Comoé Négoce Bouaké", "Comoé Négoce Conakry"
GERANTE = "mariam.conakry"
ESSAI = "ESSAI-CORRECTEUR"
CHAMPS = ["company_id", "mesure", "montant", "solde_comptable", "ecart", "montant_groupe", "figee"]
# (date, société, mesure) -> (montant, solde comptable), dans la monnaie de la société.
ATTENDU = {
    (OCT, ABJ, "creances"): (6_539_500, 4_039_500),
    (OCT, ABJ, "stock"): (54_055_800, 54_055_800),
    (OCT, BKE, "creances"): (7_028_500, 7_028_500),
    (OCT, BKE, "stock"): (57_782_600, 57_782_600),
    (OCT, CKY, "creances"): (106_281_000, 106_281_000),
    (OCT, CKY, "stock"): (860_022_800, 860_022_800),
    (NOV, ABJ, "creances"): (8_087_500, 5_587_500),
    (NOV, ABJ, "stock"): (52_082_500, 52_082_500),
    (NOV, BKE, "creances"): (9_052_500, 9_052_500),
    (NOV, BKE, "stock"): (56_739_280, 57_782_600),
    (NOV, CKY, "creances"): (113_428_000, 121_428_000),
    (NOV, CKY, "stock"): (845_934_880, 845_934_880),
}
TAUX = {OCT: 14, NOV: 15}  # francs guinéens pour un franc CFA


class _Echec(Exception):
    """Une réponse claire pour l'apprenant, pas un incident du correcteur."""


def _fr(valeur):
    return f"{valeur:,.0f}".replace(",", " ")


def _court(societe):
    return societe.rsplit(" ", 1)[-1]


def _brutes(ctx, jour, client=None):
    return (client or ctx.odoo).search_read("photo.mesure", [("date_photo", "=", jour)], CHAMPS, order="id")


def _photos(ctx, jour):
    """Prend les photos du jour et les rend : {(société, mesure): photo}."""
    etat = ctx.odoo.search_read("ir.module.module", [("name", "=", MODULE)], ["state"])
    if not etat or etat[0]["state"] != "installed":
        raise _Echec("Le module n'est pas installé : cliquez sur « Appliquer ».")
    ctx.odoo.call("photo.mesure", "prendre_photos", date_photo=jour)
    photos = {(p["company_id"][1], p["mesure"]): p for p in _brutes(ctx, jour)}
    manque = [cle for cle in ((s, m) for s in (ABJ, BKE, CKY) for m in ("creances", "stock")) if cle not in photos]
    if manque:
        raise _Echec(f"Pas de photo pour {_court(manque[0][0])} ({manque[0][1]}) au {jour}.")
    return photos


def _sans_doublon(ctx):
    """Retire les copies laissées par un essai précédent : elles bloqueraient la contrainte d'unicité de s'installer."""
    try:
        photos = ctx.odoo.search_read(
            "photo.mesure",
            [("date_photo", "in", [OCT, NOV, JANV, FEV, MARS])],
            ["date_photo", "company_id", "mesure"],
            order="id",
        )
        vues, copies = set(), []
        for p in photos:
            cle = (p["date_photo"], p["company_id"] and p["company_id"][0], p["mesure"])
            if cle in vues:
                copies.append(p["id"])
            vues.add(cle)
        if copies:
            ctx.odoo.call("photo.mesure", "unlink", ids=copies)
    except OdooError:
        return  # module absent ou incomplet : le contrôle le dira


def _controle(fonction):
    """Transforme un échec prévu (ou un refus d'Odoo) en réponse lisible, et nettoie avant et après."""

    def lance(ctx):
        _sans_doublon(ctx)
        try:
            return fonction(ctx)
        except _Echec as exc:
            return False, str(exc)
        except OdooError as exc:
            return False, f"Odoo a répondu une erreur : {exc.message[:200]}"
        finally:
            _sans_doublon(ctx)

    return lance


def _mesure(ctx, mesure, aide):
    for jour in (OCT, NOV):
        photos = _photos(ctx, jour)
        for societe in (ABJ, BKE, CKY):
            lu, voulu = photos[societe, mesure]["montant"], ATTENDU[jour, societe, mesure][0]
            if abs(lu - voulu) > 2 and photos[societe, mesure]["figee"]:
                return (
                    False,
                    f"{_court(societe)}, {jour} : la photo est figée sur une valeur fausse. Décochez « Figée ».",
                )
            if abs(lu - voulu) > 2:
                return False, f"{_court(societe)}, {jour} : {_fr(lu)}, ce n'est pas exact. {aide(jour, lu, voulu)}"
    return None


@_controle
def creances(ctx):
    def aide(jour, lu, voulu):
        if lu < voulu:
            return "Il manque du reste dû : un paiement reçu après la date est-il déjà déduit ?"
        return "C'est trop : les avoirs, les paiements déjà reçus et la date des factures sont-ils pris en compte ?"

    return _mesure(ctx, "creances", aide) or (
        True,
        "Le reste dû est celui du jour de la photo, dans les trois sociétés.",
    )


@_controle
def stock(ctx):
    def aide(jour, lu, voulu):
        if lu > 1.8 * voulu:
            return "C'est beaucoup trop : la valeur des autres sociétés est-elle comprise ?"
        return "Les quantités et le coût doivent être ceux du jour de la photo, pas ceux d'aujourd'hui."

    return _mesure(ctx, "stock", aide) or (True, "Le stock a les quantités et le coût du jour de la photo.")


@_controle
def comptabilite(ctx):
    for jour in (OCT, NOV):
        photos = _photos(ctx, jour)
        for (societe, mesure), photo in photos.items():
            montant, solde = ATTENDU[jour, societe, mesure]
            if abs(photo["solde_comptable"] - solde) > 2:
                if abs(photo["solde_comptable"] - montant) <= 2:
                    return False, f"{_court(societe)}, {mesure}, {jour} : le solde recopie la mesure et cache un écart."
                lu = _fr(photo["solde_comptable"])
                return False, f"{_court(societe)}, {mesure}, {jour} : solde comptable de {lu}, ce n'est pas exact."
            if abs(photo["ecart"] - (photo["montant"] - photo["solde_comptable"])) > 1:
                return (
                    False,
                    f"{_court(societe)}, {mesure}, {jour} : l'écart n'est pas la mesure moins la comptabilité.",
                )
    return True, "Les soldes sont exacts, et chaque écart à expliquer est visible."


@_controle
def groupe(ctx):
    for jour in (OCT, NOV):
        for (societe, mesure), photo in _photos(ctx, jour).items():
            voulu = photo["montant"] / (TAUX[jour] if societe == CKY else 1)
            if not photo["montant"]:
                return False, f"{_court(societe)}, {mesure}, {jour} : la mesure est à zéro."
            if abs(photo["montant_groupe"] - voulu) > 1:
                if societe == CKY and abs(photo["montant_groupe"] - photo["montant"]) < 1:
                    return False, "Conakry : des francs guinéens sont affichés comme des FCFA."
                return False, f"{_court(societe)}, {mesure}, {jour} : montant en FCFA inexact. Quel taux est utilisé ?"
    return True, "Chaque montant est converti au taux du jour de la photo."


@_controle
def relance(ctx):
    _photos(ctx, NOV)
    premieres = {p["id"] for p in _brutes(ctx, NOV)}
    _photos(ctx, NOV)
    lignes = _brutes(ctx, NOV)
    if len(lignes) != 6:
        return False, f"{len(lignes)} photos au {NOV} après deux passages, il en faut 6."
    if {p["id"] for p in lignes} - premieres:
        return False, "Le second passage a créé de nouvelles lignes au lieu de mettre à jour les anciennes."
    copie = {"date_photo": NOV, "company_id": lignes[0]["company_id"][0], "mesure": lignes[0]["mesure"]}
    try:
        intruse = ctx.odoo.call("photo.mesure", "create", vals_list=[copie])[0]
    except OdooError:
        return True, "Six photos après deux passages, et la base refuse un doublon."
    ctx.odoo.call("photo.mesure", "unlink", ids=[intruse])
    return False, (
        "La base accepte deux photos pour la même date, la même société et la même mesure. Si votre contrainte est "
        "déjà écrite, des doublons l'ont bloquée : ils sont retirés, cliquez de nouveau sur « Appliquer »."
    )


def _facture(ctx):
    """Facture du correcteur à Bouaké, le 10 février 2027 : crée ou modifie son montant, et le rend."""
    odoo = ctx.odoo
    societe = odoo.search_read("res.company", [("name", "=", BKE)], ["id"])[0]["id"]
    contexte = {"allowed_company_ids": [societe]}
    pieces = odoo.search_read("account.move", [("ref", "=", ESSAI)], ["state", "amount_total", "invoice_line_ids"])
    if pieces:
        piece, montant = pieces[0]["id"], 910000 if pieces[0]["amount_total"] == 640000 else 640000
        if pieces[0]["state"] == "posted":
            odoo.call("account.move", "button_draft", ids=[piece], context=contexte)
        lignes = [[1, pieces[0]["invoice_line_ids"][0], {"price_unit": montant}]]
        odoo.call("account.move", "write", ids=[piece], vals={"invoice_line_ids": lignes}, context=contexte)
    else:
        montant = 640000
        client = odoo.search_read("res.partner", [("name", "=", "Dépôt du Fleuve")], ["id"])[0]["id"]
        ligne = {"name": "Essai du correcteur", "quantity": 1, "price_unit": montant, "tax_ids": [[5, 0, 0]]}
        valeurs = {
            "move_type": "out_invoice",
            "partner_id": client,
            "invoice_date": "2027-02-10",
            "ref": ESSAI,
            "invoice_line_ids": [[0, 0, ligne]],
        }
        piece = odoo.call("account.move", "create", vals_list=[valeurs], context=contexte)[0]
    odoo.call("account.move", "action_post", ids=[piece], context=contexte)
    return montant


@_controle
def suivi_et_figee(ctx):
    _photos(ctx, NOV)  # module installé et trois sociétés photographiées, avant de créer la facture du correcteur
    figees = [p["id"] for p in ctx.odoo.search_read("photo.mesure", [("date_photo", "=", MARS)], ["id"])]
    if figees:  # une correction précédente s'est arrêtée au milieu
        ctx.odoo.call("photo.mesure", "write", ids=figees, vals={"figee": False})
    premier = _facture(ctx)
    avant, apres = _photos(ctx, JANV)[BKE, "creances"], _photos(ctx, FEV)[BKE, "creances"]
    for champ in ("montant", "solde_comptable"):
        if abs(apres[champ] - avant[champ] - premier) > 2:
            return (
                False,
                f"Bouaké : la facture de février 2027 du correcteur ({_fr(premier)}) ne se voit pas dans « {champ} ».",
            )
    fige = _photos(ctx, MARS)[BKE, "creances"]
    ctx.odoo.call("photo.mesure", "write", ids=[fige["id"]], vals={"figee": True})
    try:
        second = _facture(ctx)
        if abs(_photos(ctx, FEV)[BKE, "creances"]["montant"] - avant["montant"] - second) > 2:
            return False, "Une photo non figée doit suivre la facture corrigée quand on relance le traitement."
        ctx.odoo.call("photo.mesure", "prendre_photos", date_photo=MARS)
        lignes = [p for p in _brutes(ctx, MARS) if (p["company_id"][1], p["mesure"]) == (BKE, "creances")]
        if len(lignes) != 1:
            return False, "Relancer a créé une seconde ligne à côté de la photo figée."
        if any(abs(lignes[0][c] - fige[c]) > 1 for c in ("montant", "solde_comptable", "montant_groupe")):
            return False, "Une photo figée a changé quand le traitement a été relancé."
    finally:
        ctx.odoo.call("photo.mesure", "write", ids=[fige["id"]], vals={"figee": False})
    return True, "Les photos suivent les corrections, sauf celles qui sont figées."


@_controle
def acces(ctx):
    _photos(ctx, NOV)
    vues = {p["company_id"][1] for p in _brutes(ctx, NOV, ctx.as_user(GERANTE))}
    if not vues:
        return False, "Mariam ne voit aucune photo, pas même celles de Conakry."
    if vues != {CKY}:
        return False, f"Mariam lit les photos de {len(vues)} sociétés, elle doit voir seulement Conakry."
    return True, "Mariam lit les photos de Conakry, et seulement celles-là."


@_controle
def donnees_intactes(ctx):
    for jour in (OCT, NOV):
        for societe in (ABJ, BKE, CKY):
            lignes = ctx.odoo.call(
                "account.move.line",
                "formatted_read_group",
                domain=[
                    ("company_id.name", "=", societe),
                    ("parent_state", "=", "posted"),
                    ("account_type", "=", "asset_receivable"),
                    ("date", "<=", jour),
                ],
                aggregates=["balance:sum"],
            )
            if abs(lignes[0]["balance:sum"] - ATTENDU[jour, societe, "creances"][1]) > 2:
                return (
                    False,
                    f"{_court(societe)} : le compte clients a changé. On explique l'écart, on ne l'efface pas.",
                )
    pieces = ctx.odoo.search_read(
        "account.move", [("ref", "=", "Variation de stock"), ("state", "=", "posted")], ["id"]
    )
    mouvements = ctx.odoo.search_count("stock.move", [("state", "=", "done"), ("origin", "=", "Reprise 2026")])
    if len(pieces) != 8 or mouvements != 432:
        return (
            False,
            "Une écriture de stock ou un mouvement a été ajouté ou retiré : la photo lit, elle ne corrige pas.",
        )
    return True, "Écritures et mouvements sont intacts."


CHECKS = [
    ("creances", "Créances à la date de la photo", creances),
    ("stock", "Stock à la date de la photo", stock),
    ("comptabilite", "Solde comptable et écart", comptabilite),
    ("groupe", "Montant en FCFA au taux de la date", groupe),
    ("relance", "Aucun doublon après une relance", relance),
    ("figee", "Photos vivantes et photos figées", suivi_et_figee),
    ("acces", "Chaque gérant voit sa société", acces),
    ("garde-donnees", "Écritures et mouvements inchangés", donnees_intactes),
]
