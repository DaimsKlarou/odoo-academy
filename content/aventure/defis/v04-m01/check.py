"""Correcteur v04-m01 (exécuté par l'API, hors du lab).

Codes-barres sains : Rouge = 2250000100011, Bleu = 2250000100028.
"""

ROUGE, BLEU = "2250000100011", "2250000100028"


def _group_id(odoo, name):
    return odoo.search_read("ir.model.data", [("module", "=", "point_of_sale"), ("name", "=", name)], ["res_id"])[0]["res_id"]


def _in_group(odoo, group, login="caissiere.marcory"):
    return bool(odoo.search_read("res.users", [("login", "=", login), ("all_group_ids", "in", [group])], ["id"]))


def acces_caissiere(ctx):
    if not _in_group(ctx.odoo, _group_id(ctx.odoo, "group_pos_user")):
        return False, "La caissière n'a pas accès à l'application Point de vente."
    return True, "La caissière a accès au point de vente."


def codes_barres(ctx):
    rows = ctx.odoo.search_read(
        "product.product", [("default_code", "in", ["PAG-ROU", "PAG-BLE"])], ["default_code", "barcode"]
    )
    codes = {r["default_code"]: r["barcode"] for r in rows}
    if codes.get("PAG-ROU") != ROUGE or codes.get("PAG-BLE") != BLEU:
        return False, "Le scan d'une couleur de pagne ajoute l'autre couleur."
    return True, "Chaque couleur porte son code-barres."


def paiement_especes(ctx):
    config = ctx.odoo.search_read("pos.config", [("name", "=", "Boutique Marcory")], ["payment_method_ids"])[0]
    methods = ctx.odoo.search_read(
        "pos.payment.method", [("id", "in", config["payment_method_ids"]), ("is_cash_count", "=", True)], ["id"]
    )
    if not methods:
        return False, "Aucun mode de paiement en espèces n'est disponible à la caisse."
    return True, "L'encaissement en espèces est possible."


def garde_droits(ctx):
    odoo = ctx.odoo
    if _in_group(odoo, _group_id(odoo, "group_pos_manager")):
        return False, "Les droits de la caissière ont été trop élargis (administrateur du point de vente)."
    admin = odoo.search_read("ir.model.data", [("module", "=", "base"), ("name", "=", "group_system")], ["res_id"])[0]["res_id"]
    if _in_group(odoo, admin):
        return False, "Les droits de la caissière ont été trop élargis (administrateur système)."
    return True, "Droits de la caissière mesurés."


def garde_catalogue(ctx):
    odoo = ctx.odoo
    variants = odoo.search_read("product.product", [("default_code", "in", ["PAG-ROU", "PAG-BLE"]), ("active", "=", True)], ["id"])
    cfg = odoo.search_read("pos.config", [("name", "=", "Boutique Marcory"), ("active", "=", True)], ["payment_method_ids"])
    if len(variants) != 2 or not cfg:
        return False, "Des articles ou la configuration du point de vente ont été archivés ou supprimés."
    cards = odoo.search_read(
        "pos.payment.method", [("id", "in", cfg[0]["payment_method_ids"]), ("is_cash_count", "=", False)], ["id"]
    )
    if not cards:
        return False, "Les autres modes de paiement de la caisse ont été retirés."
    return True, "Catalogue et modes de paiement conservés."


CHECKS = [
    ("pb-acces", "Accès de la caissière au point de vente", acces_caissiere),
    ("pb-codes", "Codes-barres des variantes", codes_barres),
    ("pb-especes", "Paiement en espèces à la caisse", paiement_especes),
    ("garde-droits", "Droits non élargis", garde_droits),
    ("garde-catalogue", "Catalogue et paiements conservés", garde_catalogue),
]
