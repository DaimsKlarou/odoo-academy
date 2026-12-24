"""Correcteur du lab ventes-avances-deb-1 (exécuté par l'API, hors du lab).

Mme Aka : 500 000 + 200 000 versés, 236 000 + 177 000 utilisés, donc 287 000 FCFA disponibles. La facture ouverte de
59 000 FCFA ne diminue pas l'avance tant qu'elle n'est pas réglée avec elle.
"""

import re

ACTIFS = ("in_process", "paid")


def _paiements(ctx, recu):
    return ctx.odoo.search_read(
        "account.payment",
        [("memo", "ilike", recu), ("partner_type", "=", "customer")],
        ["amount", "state", "payment_type", "partner_id", "move_id", "memo"],
    )


def _rue(ctx, partner_id):
    return ctx.odoo.search_read("res.partner", [("id", "=", partner_id)], ["street"])[0]["street"] or ""


def avance_kouame(ctx):
    rows = ctx.odoo.search_read(
        "account.payment",
        [("partner_id.name", "=", "Kouamé Brou"), ("state", "in", ACTIFS)],
        ["amount", "payment_type", "memo", "journal_id"],
    )
    if not rows:
        return False, "Aucun paiement confirmé pour Kouamé Brou (un brouillon ne compte pas)."
    if len(rows) > 1:
        return False, "Il y a plusieurs paiements confirmés pour Kouamé Brou : il n'a versé qu'une fois."
    row = rows[0]
    if row["payment_type"] != "inbound" or round(row["amount"]) != 350_000:
        return False, "Le paiement doit être de type Recevoir, pour 350 000 FCFA."
    if "espèces" not in str(row["journal_id"]).lower():
        return False, "Le client a payé en espèces : choisissez le journal Espèces."
    if "214" not in (row["memo"] or ""):
        return False, "Le numéro du reçu (214) manque dans le Mémo."
    return True, "Avance de 350 000 FCFA enregistrée avec le reçu 214."


def bon_traore(ctx):
    actifs = [p for p in _paiements(ctx, "209") if p["state"] in ACTIFS]
    if not actifs:
        return False, "Le versement du reçu 209 n'est plus confirmé : l'argent a pourtant bien été reçu."
    if len(actifs) > 1 or round(actifs[0]["amount"]) != 200_000:
        return False, "Il doit rester un seul versement confirmé de 200 000 FCFA pour le reçu 209."
    if "anyama" not in _rue(ctx, actifs[0]["partner_id"][0]).lower():
        return False, "Le versement du reçu 209 n'est pas sur la fiche du client d'Anyama (regardez l'adresse)."
    return True, "Le versement est sur la fiche du client d'Anyama."


def doublon_annule(ctx):
    rows = _paiements(ctx, "211")
    if len(rows) < 2:
        return False, "Un des deux paiements du reçu 211 a été supprimé : la trace est perdue."
    if sum(p["state"] in ACTIFS for p in rows) != 1:
        return False, "Il doit rester exactement un paiement confirmé pour le reçu 211."
    if not any(p["state"] == "canceled" for p in rows):
        return False, "Le doublon doit être annulé, pas laissé en brouillon."
    return True, "Un seul versement compte, et le doublon annulé reste visible."


def note_aka(ctx):
    partner = ctx.odoo.search_read("res.partner", [("name", "=", "Solange Aka")], ["comment"])[0]
    messages = ctx.odoo.search_read(
        "mail.message",
        [("model", "=", "res.partner"), ("res_id", "=", partner["id"]), ("message_type", "=", "comment")],
        ["body"],
        order="id desc",
    )
    textes = [m["body"] or "" for m in messages] + [partner["comment"] or ""]
    # Les montants s'écrivent avec des espaces (simples ou insécables), des points ou rien du tout.
    textes = [re.sub(r"<[^>]+>|&nbsp;|[\s.\u00a0\u202f]", "", t) for t in textes]
    if not any(textes):
        return False, "Aucune note sur la fiche de Mme Solange Aka."
    if not any(re.search(r"(?<!\d)287000(?!\d)", t) for t in textes):
        return False, "Le montant noté n'est pas l'avance disponible : versé, moins ce qui a déjà payé des factures."
    return True, "La note indique 287 000 FCFA d'avance disponible."


def autres_intacts(ctx):
    maquis = [p for p in _paiements(ctx, "205") if p["state"] in ACTIFS and round(p["amount"]) == 400_000]
    if not maquis:
        return False, "L'avance du Maquis Le Rendez-vous (reçu 205) a été modifiée : elle était correcte."
    return True, "Les autres avances n'ont pas bougé."


CHECKS = [
    ("avance", "Avance de Kouamé Brou enregistrée", avance_kouame),
    ("homonyme", "Reçu 209 sur la bonne fiche", bon_traore),
    ("doublon", "Doublon du reçu 211 annulé", doublon_annule),
    ("disponible", "Avance disponible de Mme Aka notée", note_aka),
    ("garde-autres", "Les autres avances sont intactes", autres_intacts),
]
