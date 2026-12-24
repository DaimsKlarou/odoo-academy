"""Correcteur du lab assurance-deb-1 (exécuté par l'API, hors du lab). Aucun contrôle ne dépend de la date du jour.

Abo : police 0412, bris de glace, franchise 25 000. Lago : 260 000 encore dus sur 360 000. Ekra : effet le
01/11/2026 + 90 jours = 30/01/2027.
"""

import re
import unicodedata
from html import unescape

NUMEROS = ("POL-AUTO-0188", "POL-AUTO-0412", "POL-SAN-0977", "POL-SAN-1043")


def _simple(texte):
    """Texte sans balises, sans accents, en minuscules ; les retours à la ligne sont gardés."""
    texte = unescape(re.sub(r"<[^>]+>", "\n", texte or ""))
    texte = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in texte if not unicodedata.combining(c)).lower()


def _reponse(ctx, numero):
    """Dernière note de la police qui contient une ligne « Réponse : … » : (oui/non, texte complet)."""
    polices = ctx.odoo.search_read("x_police", [("x_name", "=", numero)], ["id"])
    if not polices:
        return None
    notes = ctx.odoo.search_read(
        "mail.message",
        [("model", "=", "x_police"), ("res_id", "=", polices[0]["id"])],
        ["body"],
        order="id desc",
    )
    for note in notes:
        texte = _simple(note["body"])
        trouve = re.search(r"reponse\s*:\s*(oui|non)\b", texte)
        if trouve and not re.search(r"reponse\s*:\s*oui\s+ou\s+non", texte):
            return trouve[1], texte
    return None


def _nombres(texte):
    """Montants écrits dans la note : 25 000, 25.000 et 25000 se valent."""
    return {int(re.sub(r"\D", "", n)) for n in re.findall(r"\d{1,3}(?:[ .,]\d{3})+(?!\d)|\d+", texte)}


def _date_trouvee(texte):
    compact = re.sub(r"\s+", " ", texte)
    return bool(re.search(r"\b30 ?[/.-] ?0?1 ?[/.-] ?(20)?27\b|\b2027-01-30\b|\b30 janvier 2027\b", compact))


def reponse_abo(ctx):
    if _reponse(ctx, "POL-AUTO-0188") and not _reponse(ctx, "POL-AUTO-0412"):
        return False, "Votre réponse est sur une police résiliée : Mme Abo a un autre contrat."
    reponse = _reponse(ctx, "POL-AUTO-0412")
    if not reponse:
        return False, "Aucune note avec une ligne « Réponse : OUI » ou « Réponse : NON » sur la police de Mme Abo."
    if reponse[0] != "oui":
        return False, "Mme Abo : reprenez dans l'ordre la période, la prime payée, puis les garanties du produit."
    if "bris" not in reponse[1] and "glace" not in reponse[1]:
        return False, "Mme Abo : dans le motif, nommez la garantie qui joue pour ce pare-brise."
    if 25_000 not in _nombres(reponse[1]):
        return False, "Mme Abo : le montant qui restera à sa charge manque ou n'est pas le bon. Lisez la garantie."
    return True, "Mme Abo est couverte : garantie bris de glace, 25 000 FCFA à sa charge."


def reponse_lago(ctx):
    reponse = _reponse(ctx, "POL-SAN-0977")
    if not reponse:
        return False, "Aucune note avec une ligne « Réponse : OUI » ou « Réponse : NON » sur la police de M. Lago."
    if reponse[0] != "non":
        return False, "M. Lago : l'état de la fiche ne suffit pas. Contrôlez les factures, période par période."
    if not re.search(r"prime|impay|paye|regle|factur|solde", reponse[1]):
        return False, "M. Lago : le motif doit dire ce qui empêche la garantie de jouer."
    if 260_000 not in _nombres(reponse[1]):
        return False, "M. Lago : le montant qu'il doit encore verser manque ou n'est pas le bon."
    return True, "M. Lago n'est pas couvert : il reste 260 000 FCFA à verser sur la prime."


def reponse_ekra(ctx):
    reponse = _reponse(ctx, "POL-SAN-1043")
    if not reponse:
        return False, "Aucune note de réponse sur la police qui couvre Mme Ekra. Elle n'en est pas le souscripteur."
    if reponse[0] != "non":
        return False, "Mme Ekra : la prime est payée, mais lisez toute la ligne de la garantie concernée."
    if not re.search(r"carence|attente|delai", reponse[1]):
        return False, "Mme Ekra : le motif doit nommer ce qui retarde la garantie."
    if not _date_trouvee(reponse[1]):
        return False, "Mme Ekra : le premier jour couvert manque ou est faux. Relisez les conditions du produit."
    return True, "Mme Ekra sera couverte en optique à partir du 30/01/2027."


def garde_polices(ctx):
    champs = ["x_name", "x_etat", "x_date_effet", "x_date_echeance", "x_prime_annuelle"]
    lues = {p["x_name"]: p for p in ctx.odoo.search_read("x_police", [], champs)}
    attendues = {
        "POL-AUTO-0188": ("resiliee", "2025-03-01", "2026-02-28", 210_000),
        "POL-AUTO-0412": ("vigueur", "2026-03-01", "2027-02-28", 240_000),
        "POL-SAN-0977": ("vigueur", "2025-12-01", "2027-11-30", 360_000),
        "POL-SAN-1043": ("vigueur", "2026-11-01", "2027-10-31", 1_080_000),
    }
    if set(lues) != set(NUMEROS):
        return False, "Une police a été créée, renommée ou supprimée : il fallait seulement consulter."
    for numero, attendu in attendues.items():
        lue = tuple(str(lues[numero][c]) for c in champs[1:4]) + (round(lues[numero]["x_prime_annuelle"]),)
        if lue != attendu:
            return False, f"La police {numero} a été modifiée : remettez son état, ses dates et sa prime d'origine."
    return True, "Les polices n'ont pas été modifiées."


def garde_factures(ctx):
    factures = ctx.odoo.search_read(
        "account.move", [("move_type", "in", ["out_invoice", "out_refund"])], ["state", "amount_residual"]
    )
    if len(factures) != 5 or any(f["state"] != "posted" for f in factures):
        return False, "Une facture de prime a été créée, annulée ou remise en brouillon."
    reste = round(sum(f["amount_residual"] for f in factures))
    if reste != 260_000 or ctx.odoo.search_count("account.payment", []) != 5:
        return False, "Un paiement a été enregistré ou annulé : vous deviez seulement constater."
    if ctx.odoo.search_count("x_sinistre", []):
        return False, "Un sinistre a été ouvert : ce n'était pas demandé."
    return True, "Factures, paiements et sinistres intacts."


CHECKS = [
    ("abo", "Réponse à Mme Abo", reponse_abo),
    ("lago", "Réponse à M. Lago", reponse_lago),
    ("ekra", "Réponse à Mme Ekra", reponse_ekra),
    ("garde-polices", "Polices non modifiées", garde_polices),
    ("garde-factures", "Factures, paiements et sinistres intacts", garde_factures),
]
