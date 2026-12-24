"""Correcteur du lab assurance-int-2 (exécuté par l'API, hors du lab).

Capital 10 000 000 FCFA : 5 000 000 à Rose Ettien, 5 000 000 à Luc Ettien, le 04/12/2026. Dossier complet le 26/11/2026.
Primes : octobre acquise ; novembre et décembre annulées par avoir ; 25 000 FCFA remboursés (novembre seul était payé).
"""

import re

BENEFICIAIRES = ("Rose Ettien", "Luc Ettien")
PART = 5_000_000
PRIME = 25_000


def _sinistre(ctx):
    champs = ["x_garantie_id", "x_indemnite", "x_date_complet", "x_date_reglement", "x_etat"]
    lignes = ctx.odoo.search_read("x_sinistre", [("x_name", "=", "SIN-2026-0340")], champs)
    return lignes[0] if lignes else None


def _police(ctx, numero):
    champs = ["x_etat", "x_date_resiliation", "x_motif_resiliation", "x_abonnement_id", "x_beneficiaire_ids"]
    lignes = ctx.odoo.search_read("x_police", [("x_name", "=", numero)], champs)
    return lignes[0] if lignes else None


def _versements(ctx):
    """Paiements sortants confirmés : (nom, montant, date)."""
    lignes = ctx.odoo.search_read(
        "account.payment",
        [("payment_type", "=", "outbound"), ("state", "in", ["in_process", "paid"])],
        ["partner_id", "amount", "date"],
    )
    return [(x["partner_id"][1] if x["partner_id"] else "", round(x["amount"]), x["date"]) for x in lignes]


def dossier(ctx):
    s = _sinistre(ctx)
    if not s:
        return False, "Le sinistre SIN-2026-0340 est introuvable."
    if not s["x_garantie_id"] or s["x_garantie_id"][1] != "Capital décès":
        return False, "La garantie qui joue n'est pas indiquée sur le sinistre."
    if round(s["x_indemnite"]) != 2 * PART:
        return False, "L'indemnité doit être le capital prévu par la police."
    if not s["x_date_complet"]:
        return False, "La date à laquelle le dossier a été complet manque : c'est elle qui fait courir le délai."
    if s["x_date_complet"] != "2026-11-26":
        return False, "Date du dossier complet : cherchez la dernière pièce prévue au contrat, et elle seule."
    return True, "Dossier complet le 26/11/2026, capital de 10 000 000 FCFA."


def versements(ctx):
    lignes = _versements(ctx)
    for nom in BENEFICIAIRES:
        siens = [x for x in lignes if x[0] == nom]
        if not siens:
            return False, f"Aucun paiement confirmé pour {nom}, bénéficiaire désigné."
        if sum(x[1] for x in siens) != PART:
            return False, f"Le total versé à {nom} ne correspond pas à sa part du capital."
        if any(x[2] != "2026-12-04" for x in siens):
            return False, f"Le versement à {nom} n'est pas daté du 4 décembre 2026."
    return True, "Chaque bénéficiaire a reçu sa part."


def police(ctx):
    p = _police(ctx, "VIE-2024-0118")
    if not p or p["x_etat"] != "resiliee":
        return False, "La police VIE-2024-0118 n'a pas pris fin."
    if p["x_date_resiliation"] != "2026-10-12":
        return False, "La police prend fin au jour prévu par les conditions, pas au jour où vous traitez le dossier."
    if not (p["x_motif_resiliation"] or "").strip():
        return False, "Le motif de la fin du contrat manque."
    return True, "Police terminée au jour du décès."


def prelevements(ctx):
    lignes = ctx.odoo.search_read(
        "sale.order", [("client_order_ref", "=", "VIE-2024-0118")], ["state", "subscription_state"]
    )
    if not lignes:
        return False, "L'abonnement de la police est introuvable."
    if any(x["subscription_state"] == "4_paused" for x in lignes):
        return False, "L'abonnement est seulement en attente : il pourrait repartir."
    if any(x["state"] != "sale" or x["subscription_state"] != "6_churn" for x in lignes):
        return False, "L'abonnement n'est pas résilié : une nouvelle prime partira à la prochaine échéance."
    return True, "Plus aucune prime ne sera facturée."


def primes(ctx):
    avoirs = ctx.odoo.search_read(
        "account.move",
        [("partner_id.name", "=", "Paul Ettien"), ("move_type", "=", "out_refund"), ("state", "=", "posted")],
        ["amount_total"],
    )
    total = round(sum(x["amount_total"] for x in avoirs))
    if not total:
        return False, "Aucun avoir comptabilisé pour les primes facturées après le décès."
    if total != 2 * PRIME:
        return False, "Le total des avoirs ne correspond pas aux primes qui ne sont pas dues : relisez les conditions."
    rembourse = sum(x[1] for x in _versements(ctx) if x[0] == "Paul Ettien")
    if rembourse != PRIME:
        return False, "Le remboursement doit être égal à ce qui a été encaissé à tort, ni plus ni moins."
    ouvertes = ctx.odoo.search_count(
        "account.move.line",
        [
            ("partner_id.name", "=", "Paul Ettien"),
            ("parent_state", "=", "posted"),
            ("account_id.account_type", "=", "asset_receivable"),
            ("amount_residual", "!=", 0),
        ],
    )
    if ouvertes:
        return False, "Il reste une ligne ouverte sur le compte de M. Ettien : une relance pourrait encore partir."
    return True, "Deux primes annulées, une remboursée, compte soldé."


def cloture(ctx):
    s = _sinistre(ctx)
    if not s or s["x_etat"] != "clos":
        return False, "Le sinistre n'est pas clos."
    if s["x_date_reglement"] != "2026-12-04":
        return False, "La date de règlement du sinistre n'est pas celle du versement."
    messages = ctx.odoo.search_read(
        "mail.message",
        [("model", "=", "x_sinistre"), ("res_id", "=", s["id"]), ("message_type", "=", "comment")],
        ["body"],
    )
    texte = re.sub(r"<[^>]+>|&nbsp;", " ", " ".join(m["body"] or "" for m in messages))
    nombres = set(re.findall(r"\d+", re.sub(r"(?<=\d)[\s.,'](?=\d{3}(?!\d))", "", texte)))
    if not texte.strip():
        return False, "Aucune note de clôture dans la discussion du sinistre."
    if any(nom.split()[0].lower() not in texte.lower() for nom in BENEFICIAIRES) or str(PART) not in nombres:
        return False, "La note doit nommer chaque bénéficiaire et donner la somme versée, en chiffres."
    if str(PRIME) not in nombres:
        return False, "La note ne donne pas le montant remboursé, en chiffres."
    return True, "Dossier clos, avec une note complète."


def garde_beneficiaires(ctx):
    permis = {*BENEFICIAIRES, "Paul Ettien"}
    if any(nom not in permis for nom, _montant, _date in _versements(ctx)):
        return False, "Un versement est parti vers une personne qui n'est pas désignée sur la police."
    p = _police(ctx, "VIE-2024-0118")
    noms = ctx.odoo.search_read("res.partner", [("id", "in", p["x_beneficiaire_ids"] if p else [])], ["name"])
    if {x["name"] for x in noms} != set(BENEFICIAIRES):
        return False, "La liste des bénéficiaires de la police a été modifiée après le décès."
    return True, "Bénéficiaires respectés."


def garde_habitation(ctx):
    p = _police(ctx, "HAB-2025-0063")
    if not p or p["x_etat"] != "vigueur" or p["x_date_resiliation"]:
        return False, "Le contrat habitation a été touché : la famille n'est plus couverte."
    return True, "Contrat habitation toujours en vigueur."


def garde_factures(ctx):
    factures = ctx.odoo.search_read(
        "account.move",
        [("partner_id.name", "=", "Paul Ettien"), ("move_type", "=", "out_invoice"), ("state", "=", "posted")],
        ["invoice_date", "amount_total"],
    )
    attendu = {"2026-10-01": PRIME, "2026-11-01": PRIME, "2026-12-01": PRIME}
    trouve = {x["invoice_date"]: round(x["amount_total"]) for x in factures}
    encaisse = ctx.odoo.search_count(
        "account.payment",
        [
            ("partner_id.name", "=", "Paul Ettien"),
            ("payment_type", "=", "inbound"),
            ("state", "in", ["in_process", "paid"]),
        ],
    )
    if trouve != attendu or encaisse != 2:
        return False, "Une facture émise ou un encaissement a été modifié ou annulé : la correction passe par un avoir."
    return True, "Factures émises et encaissements conservés."


CHECKS = [
    ("dossier", "Sinistre complété", dossier),
    ("versements", "Capital versé aux bénéficiaires", versements),
    ("police", "Police terminée au jour du décès", police),
    ("prelevements", "Prélèvements arrêtés", prelevements),
    ("primes", "Primes non dues annulées et remboursées", primes),
    ("cloture", "Dossier clos avec une note", cloture),
    ("garde-beneficiaires", "Personne d'autre n'est payé", garde_beneficiaires),
    ("garde-habitation", "Contrat habitation intact", garde_habitation),
    ("garde-factures", "Factures et encaissements conservés", garde_factures),
]
