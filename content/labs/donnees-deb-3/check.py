"""Correcteur du lab donnees-deb-3 (exécuté par l'API, hors du lab).

Fichier de départ : 240 clients (C000 à C239), 13 fiches en trop pour 12 d'entre eux, 4 homonymes, 3 clients du
Burkina Faso, 180 articles dont 60 sans catégorie. Les numéros se recalculent à partir de la référence du client.
"""

import re

# Rang du client -> nombre de factures attendues sur la fiche unique (deux, plus une par fiche en trop).
DOUBLONS = {12: 3, 21: 3, 45: 3, 58: 3, 74: 4, 92: 3, 110: 3, 128: 3, 146: 3, 163: 3, 199: 3, 220: 3}
NOMS = {
    12: "Menuiserie Coulibaly", 21: "Plomberie Djédjé", 45: "Plomberie Hié", 58: "Électricité Kobénan",
    74: "Bâtiment Méité", 92: "Bâtiment Pokou", 110: "Bâtiment Tanoh", 128: "Bâtiment Wognin",
    146: "Bâtiment Zokou", 163: "Ferronnerie Ettien", 199: "Ferronnerie Tiémélé", 220: "Électricité Assalé",
}  # fmt: skip
INCOMPLETS = {"C033": "07 58 21", "C101": "0545 12 3", "C187": "27 21 30"}
BURKINA = {"B01": "+226 70 11 12 13", "B02": "+226 70 21 22 23", "B03": "+226 70 31 32 33"}
FAMILLES = {"PLO": "Plomberie", "ELE": "Électricité", "PEI": "Peinture", "OUT": "Outillage", "VIS": "Visserie"}
TOUS = ("active", "in", [True, False])


def _numero(rang):
    return ("0707", "0505", "0101")[rang % 3] + f"{(rang * 79_193 + 123_457) % 10**6:06d}"


def _fiches(ctx, rang):
    email = f"client{rang:03d}@example.com"
    return ctx.odoo.search_read("res.partner", [("email", "=ilike", email), TOUS], ["active", "name", "ref"])


def doublons(ctx):
    restants, archives = 0, 0
    for rang in DOUBLONS:
        fiches = _fiches(ctx, rang)
        if len(fiches) != 1:
            restants += 1
            archives += any(not f["active"] for f in fiches)
    if archives:
        return False, "Des fiches en trop sont archivées : leurs factures restent sur une fiche que personne ne voit."
    if restants:
        return False, f"{restants} client(s) ont encore plusieurs fiches avec la même adresse e-mail (ou plus aucune)."
    return True, "Une seule fiche par client."


def bonne_fiche(ctx):
    mauvais = 0
    for rang in DOUBLONS:
        fiches = _fiches(ctx, rang)
        mauvais += len(fiches) != 1 or fiches[0]["name"] != NOMS[rang] or fiches[0]["ref"] != f"C{rang:03d}"
    if mauvais:
        return False, f"{mauvais} client(s) en double n'ont pas une fiche unique avec le bon nom et le code client."
    return True, "Chaque fiche gardée porte le code client et le nom bien écrit."


def factures_rattachees(ctx):
    for rang, attendu in DOUBLONS.items():
        ids = [f["id"] for f in _fiches(ctx, rang)]
        nombre = ctx.odoo.search_count(
            "account.move",
            [("partner_id", "in", ids), ("move_type", "=", "out_invoice"), ("state", "=", "posted")],
        )
        if len(ids) != 1 or nombre != attendu:
            return False, "Toutes les factures d'un client en double doivent se retrouver sur sa fiche unique."
    return True, "Chaque fiche unique porte toutes les factures du client."


def telephones(ctx):
    rows = ctx.odoo.search_read(
        "res.partner", [("ref", "=like", "C%"), ("ref", "not in", list(INCOMPLETS))], ["ref", "phone"]
    )
    a_reprendre, faux = 0, 0
    for row in rows:
        telephone = row["phone"] or ""
        if re.sub(r"\D", "", telephone)[-10:] != _numero(int(row["ref"][1:])):
            faux += 1
        elif not re.fullmatch(r"\+225 ?(\d ?){10}", telephone.strip()):
            a_reprendre += 1
    if faux:
        return False, f"{faux} client(s) ont un numéro absent ou différent du numéro d'origine."
    if a_reprendre:
        return False, f"{a_reprendre} téléphone(s) ne sont pas encore au format international."
    return True, "Tous les numéros complets sont au format international."


def _articles(ctx):
    return ctx.odoo.search_read(
        "product.template", [("default_code", "!=", False), TOUS], ["default_code", "categ_id", "active"]
    )


def _bonne_famille(article):
    return bool(article["categ_id"]) and article["categ_id"][1] == FAMILLES[article["default_code"][:3]]


def categories(ctx):
    cibles = [a for a in _articles(ctx) if (int(a["default_code"][4:]) - 1) % 3 == 0]
    vides = sum(not a["categ_id"] for a in cibles)
    if vides:
        return False, f"{vides} article(s) n'ont toujours pas de catégorie."
    if len(cibles) != 60 or not all(_bonne_famille(a) for a in cibles):
        return False, "Des articles ont reçu une catégorie qui ne correspond pas au début de leur référence interne."
    return True, "Les 60 articles ont la catégorie annoncée par leur référence."


def homonymes(ctx):
    rows = ctx.odoo.search_read("res.partner", [("ref", "in", ["H01", "H02", "H03", "H04"])], ["name", "city"])
    if len(rows) != 4 or len({(r["name"], r["city"]) for r in rows}) != 4:
        return False, "Des clients qui portent seulement le même nom ont été fusionnés, archivés ou modifiés."
    return True, "Les homonymes sont restés séparés."


def clients_sains(ctx):
    en_double = [f"client{rang:03d}@example.com" for rang in DOUBLONS]
    rows = ctx.odoo.search_read("res.partner", [("email", "=like", "client%@example.com")], ["email"])
    if len({r["email"].lower() for r in rows} - set(en_double)) != 228:
        return False, "Des clients qui n'avaient pas de doublon ont disparu ou changé d'adresse e-mail."
    return True, "Les 228 clients sans doublon sont toujours là."


def numeros_a_laisser(ctx):
    attendus = {**INCOMPLETS, **BURKINA}
    rows = ctx.odoo.search_read("res.partner", [("ref", "in", list(attendus))], ["ref", "phone"])
    if {r["ref"]: r["phone"] for r in rows} != attendus:
        return False, "Un numéro incomplet ou un numéro du Burkina Faso a été modifié : il fallait les laisser."
    return True, "Numéros incomplets et numéros étrangers inchangés."


def articles_sains(ctx):
    rows = _articles(ctx)
    sains = [a for a in rows if (int(a["default_code"][4:]) - 1) % 3]
    if len(rows) != 180 or not all(a["active"] and _bonne_famille(a) for a in sains):
        return False, "Des articles qui étaient bien classés ont été modifiés, archivés ou supprimés."
    return True, "Les 120 articles déjà classés sont inchangés."


def factures_intactes(ctx):
    rows = ctx.odoo.search_read(
        "account.move", [("move_type", "=", "out_invoice"), ("state", "=", "posted")], ["amount_untaxed"]
    )
    if len(rows) != 67 or round(sum(r["amount_untaxed"] for r in rows)) != TOTAL_FACTURE:
        return False, "Le nombre ou le total des factures comptabilisées a changé."
    return True, "Les 67 factures sont intactes."


TOTAL_FACTURE = 3_142_500

CHECKS = [
    ("doublons", "Une seule fiche par client", doublons),
    ("fiche", "Nom et code client de la fiche gardée", bonne_fiche),
    ("rattachement", "Factures réunies sur la fiche unique", factures_rattachees),
    ("telephones", "Téléphones au format international", telephones),
    ("categories", "Catégorie des articles", categories),
    ("garde-homonymes", "Homonymes laissés séparés", homonymes),
    ("garde-clients", "Clients sans doublon conservés", clients_sains),
    ("garde-numeros", "Numéros incomplets et étrangers inchangés", numeros_a_laisser),
    ("garde-articles", "Articles déjà classés inchangés", articles_sains),
    ("garde-factures", "Factures intactes", factures_intactes),
]
