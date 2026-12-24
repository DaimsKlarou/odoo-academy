"""Correcteur du lab transit-int-1 (exécuté par l'API, hors du lab).

Estimé 8 230 000 ; réel 8 810 000 dont 240 000 de surestaries non prévues ; écart 580 000 FCFA.
Facture : débours 8 570 000 sans TVA, honoraires 450 000 + 81 000 de TVA, total 9 101 000 FCFA.
Réclamation : 12 x 45 000 + 20 x 45 000 + 10 x 22 500 - 165 000 = 1 500 000 FCFA.
"""

import re
import unicodedata

DOSSIER = "LT-2026-0118"
AUTRE = "LT-2026-0121"
CLIENT = "Comptoir Ménager de Tiébissou"
REEL = {"fret": 3_350_000, "droits": 4_260_000, "manutention": 650_000, "livraison": 310_000, "surestaries": 240_000}
ESTIME = {"fret": 3_200_000, "droits": 4_100_000, "manutention": 650_000, "livraison": 280_000}
DEBOURS = 8_570_000
HONORAIRES = 450_000
ECART = 580_000
RECLAMATION = 1_500_000


def _nombres(texte):
    """Nombres d'un texte, quels que soient les séparateurs de milliers."""
    texte = re.sub(r"<[^>]+>|&nbsp;", " ", texte or "")
    return set(re.findall(r"\d+", re.sub(r"(?<=\d)[\s.,'](?=\d{3}(?!\d))", "", texte)))


def _simple(texte):
    return unicodedata.normalize("NFKD", texte or "").encode("ascii", "ignore").decode().lower()


def _dossier(ctx, numero=DOSSIER):
    lignes = ctx.odoo.search_read("x_dossier", [("x_name", "=", numero)], ["x_etat", "x_date_livraison"])
    return lignes[0] if lignes else None


def _frais(ctx, numero=DOSSIER):
    champs = ["x_nature", "x_montant_estime", "x_montant_reel", "x_piece"]
    return ctx.odoo.search_read("x_frais", [("x_dossier_id.x_name", "=", numero)], champs)


def _total(lignes, champ):
    totaux = {}
    for x in lignes:
        totaux[x["x_nature"]] = totaux.get(x["x_nature"], 0) + round(x[champ])
    return {nature: montant for nature, montant in totaux.items() if montant}


def frais(ctx):
    lignes = _frais(ctx)
    reel = _total(lignes, "x_montant_reel")
    if not reel:
        return False, "Aucun montant réel n'est saisi sur les frais du dossier."
    if "surestaries" not in reel:
        return False, "Une dépense payée pour ce dossier n'apparaît pas dans ses frais, sous sa nature."
    for nature, montant in REEL.items():
        if reel.get(nature) != montant:
            return False, (
                f"Frais « {nature} » : le montant réel ne correspond pas aux pièces de ce dossier. "
                "Cherchez toutes les pièces qui le concernent, et elles seules."
            )
    if set(reel) != set(REEL):
        return False, "Le dossier contient un frais réel qui ne correspond à aucune pièce payée."
    if any(x["x_montant_reel"] and not (x["x_piece"] or "").strip() for x in lignes):
        return False, "Il manque le numéro d'une pièce justificative."
    return True, "Coût réel : 8 810 000 FCFA, pièces à l'appui."


def _factures(ctx):
    return ctx.odoo.search_read(
        "account.move",
        [("partner_id.name", "=", CLIENT), ("move_type", "=", "out_invoice"), ("state", "=", "posted")],
        ["invoice_date", "amount_total"],
    )


def facture(ctx):
    factures = _factures(ctx)
    if not factures:
        return False, "Aucune facture confirmée pour le client du dossier."
    lignes = ctx.odoo.search_read(
        "account.move.line",
        [("move_id", "in", [x["id"] for x in factures]), ("display_type", "=", "product")],
        ["price_subtotal", "price_total", "account_id"],
    )
    sans_tva = [x for x in lignes if round(x["price_total"]) == round(x["price_subtotal"])]
    avec_tva = [x for x in lignes if x not in sans_tva]
    if round(sum(x["price_subtotal"] for x in avec_tva)) != HONORAIRES:
        return False, "Seuls les honoraires convenus doivent porter la TVA, pour leur montant hors taxes exact."
    total = round(sum(x["price_subtotal"] for x in sans_tva))
    if total == DEBOURS + REEL["surestaries"]:
        return False, "Le client paie une dépense qui reste à la charge de Lagune Transit."
    if total != DEBOURS:
        return False, "Les débours facturés ne sont pas égaux, au franc près, à ce qui a été payé pour le client."
    if any(not x["account_id"][1].startswith("4731") for x in sans_tva):
        return False, "Des débours sont comptés en ventes : ils doivent solder le compte de tiers des pièces payées."
    if round(sum(x["amount_total"] for x in factures)) != DEBOURS + HONORAIRES + 81_000:
        return False, "Le total à payer par le client n'est pas le bon : contrôlez le taux de TVA."
    if any(x["invoice_date"] != "2026-10-30" for x in factures):
        return False, "La facture n'est pas datée du 30 octobre 2026."
    return True, "Facture juste : 9 101 000 FCFA, dont 450 000 d'honoraires hors taxes."


def reclamation(ctx):
    documents = ctx.odoo.search_read(
        "x_document",
        [("x_dossier_id.x_name", "=", DOSSIER), ("x_type", "=", "autre")],
        ["x_name", "x_remarque", "x_etat"],
    )
    trouves = [x for x in documents if "reclamation" in _simple(f"{x['x_name']} {x['x_remarque'] or ''}")]
    if not trouves:
        return False, "Aucun document de type « Autre » ne parle de la réclamation dans ce dossier."
    if not any(str(RECLAMATION) in _nombres(x["x_remarque"]) for x in trouves):
        return False, (
            "Le montant réclamé, attendu en remarque, n'est pas le bon : relisez le constat, "
            "ce qui peut encore se vendre et le certificat d'assurance."
        )
    if any(x["x_etat"] != "attendu" for x in trouves):
        return False, "L'assureur n'a pas encore répondu : l'état du document doit le montrer."
    return True, "Réclamation de 1 500 000 FCFA enregistrée, réponse attendue."


def cloture(ctx):
    d = _dossier(ctx)
    if not d or d["x_etat"] != "clos":
        return False, "Le dossier LT-2026-0118 n'est pas clos."
    if d["x_date_livraison"] != "2026-10-14":
        return False, "La date de livraison du dossier manque ou ne correspond pas à la discussion."
    conteneurs = ctx.odoo.search_read("x_conteneur", [("x_dossier_id", "=", d["id"])], ["x_date_retour"])
    if not conteneurs or any(x["x_date_retour"] != "2026-10-22" for x in conteneurs):
        return False, "La date de retour du conteneur vide manque ou n'est pas la bonne."
    return True, "Dossier clos, dates complètes."


def note(ctx):
    d = _dossier(ctx)
    messages = ctx.odoo.search_read(
        "mail.message",
        [("model", "=", "x_dossier"), ("res_id", "=", d["id"] if d else 0), ("message_type", "=", "comment")],
        ["body"],
    )
    nombres = [_nombres(m["body"]) for m in messages]
    if not any(str(ECART) in x for x in nombres):
        return False, "Aucune note de la discussion ne donne l'écart total entre l'estimé et le réel, en chiffres."
    if not any(str(RECLAMATION) in x for x in nombres):
        return False, "La note ne donne pas le montant réclamé, en chiffres."
    return True, "Note de clôture complète."


def garde_estimations(ctx):
    if _total(_frais(ctx), "x_montant_estime") != ESTIME:
        return False, "Les estimations du dossier ont été modifiées : l'écart ne veut plus rien dire."
    return True, "Estimations conservées."


def garde_pieces(ctx):
    lignes = ctx.odoo.search_read(
        "account.move",
        [("move_type", "in", ["in_invoice", "in_refund"]), ("state", "=", "posted")],
        ["ref", "amount_total"],
    )
    attendu = {
        "CMG-8841": 3_350_000,
        "CMG-8850": 2_900_000,
        "LIQ-30412": 4_260_000,
        "MQS-5527": 730_000,
        "MQS-A071": 80_000,
        "TDC-1190": 310_000,
        "CMG-9013": 240_000,
    }
    if {x["ref"]: round(x["amount_total"]) for x in lignes} != attendu or len(lignes) != len(attendu):
        return False, "Une pièce fournisseur déjà enregistrée a été modifiée, annulée ou ajoutée."
    return True, "Pièces fournisseurs intactes."


def garde_autre(ctx):
    d = _dossier(ctx, AUTRE)
    lignes = _frais(ctx, AUTRE)
    if not d or d["x_etat"] != "douane" or len(lignes) != 2 or any(x["x_montant_reel"] for x in lignes):
        return False, "Le dossier LT-2026-0121, encore en cours, a été modifié."
    return True, "Dossier LT-2026-0121 intact."


CHECKS = [
    ("frais", "Coût réel du dossier", frais),
    ("facture", "Facture du client", facture),
    ("reclamation", "Réclamation à l'assureur", reclamation),
    ("cloture", "Dossier clos et dates complètes", cloture),
    ("note", "Note de clôture", note),
    ("garde-estimations", "Estimations conservées", garde_estimations),
    ("garde-pieces", "Pièces fournisseurs intactes", garde_pieces),
    ("garde-autre", "Autre dossier intact", garde_autre),
]
