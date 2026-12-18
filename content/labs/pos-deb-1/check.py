"""Correcteur pos-deb-1 (exécuté par l'API, hors du lab).

Chaque vérification accepte toutes les façons légitimes de faire (interface ou autre) : on contrôle le résultat
dans la base, pas le chemin suivi.
"""

DONE = ["paid", "done", "invoiced"]
CTX = {"active_test": False}


def _kiosque(odoo):
    rows = odoo.search_read("pos.config", [("name", "ilike", "treichville")], ["id", "name", "payment_method_ids"])
    return rows[0] if rows else None


def _group(odoo, name):
    return odoo.search_read("ir.model.data", [("module", "=", "point_of_sale"), ("name", "=", name)], ["res_id"])[0]["res_id"]


def _koffi_groups(odoo):
    rows = odoo.search_read("res.users", [("login", "=", "caissier.treichville")], ["all_group_ids"], context=CTX)
    return set(rows[0]["all_group_ids"]) if rows else None


def _methods(odoo, kiosque):
    return odoo.search_read(
        "pos.payment.method", [("id", "in", kiosque["payment_method_ids"])], ["id", "name", "type", "config_ids"]
    )


def point_de_vente(ctx):
    kiosque = _kiosque(ctx.odoo)
    if not kiosque:
        return False, "Aucun point de vente « Kiosque Treichville »."
    return True, f"Point de vente « {kiosque['name']} » créé."


def especes(ctx):
    kiosque = _kiosque(ctx.odoo)
    if not kiosque:
        return False, "Le kiosque n'existe pas encore."
    cash = [m for m in _methods(ctx.odoo, kiosque) if m["type"] == "cash"]
    if not cash:
        return False, "Le kiosque n'a aucun mode de paiement en espèces."
    if any(len(m["config_ids"]) > 1 for m in cash):
        return False, "Les espèces du kiosque sont mélangées avec celles d'une autre caisse."
    return True, f"Espèces propres au kiosque : {cash[0]['name']}."


def mobile_money(ctx):
    kiosque = _kiosque(ctx.odoo)
    if not kiosque:
        return False, "Le kiosque n'existe pas encore."
    momo = [m for m in _methods(ctx.odoo, kiosque) if "mobile" in m["name"].lower()]
    if not momo:
        return False, "Aucun mode de paiement « Mobile Money » n'est proposé au kiosque."
    if momo[0]["type"] != "bank":
        return False, "Le Mobile Money doit être un mode de paiement de type banque (ni espèces, ni compte client)."
    return True, "Mobile Money proposé au kiosque, enregistré sur un journal de banque."


def huile(ctx):
    rows = ctx.odoo.search_read("product.product", [("default_code", "=", "HUI-1")], ["available_in_pos", "list_price"])
    if not rows:
        return False, "L'huile de palme 1 L a disparu du catalogue."
    if not rows[0]["available_in_pos"]:
        return False, "L'huile de palme 1 L n'est pas disponible en caisse."
    if round(rows[0]["list_price"]) != 1800:
        return False, f"L'huile de palme 1 L est à {rows[0]['list_price']:g} FCFA au lieu de 1 800."
    return True, "Huile de palme 1 L vendable en caisse à 1 800 FCFA."


def caissier(ctx):
    groups = _koffi_groups(ctx.odoo)
    if groups is None:
        return False, "Le compte de Koffi Yao a disparu."
    if _group(ctx.odoo, "group_pos_user") not in groups:
        return False, "Koffi Yao ne peut pas encore encaisser."
    if _group(ctx.odoo, "group_pos_manager") in groups:
        return False, "Koffi Yao est administrateur du Point de vente : il pourrait modifier la configuration."
    return True, "Koffi Yao encaisse avec le droit « Utilisateur »."


def _kiosk_lines(odoo, kiosque, extra):
    return odoo.search_read(
        "pos.order.line",
        [("order_id.session_id.config_id", "=", kiosque["id"]), ("order_id.state", "in", DONE), *extra],
        ["order_id", "product_id", "qty", "refunded_orderline_id"],
    )


def vente(ctx):
    kiosque = _kiosque(ctx.odoo)
    if not kiosque:
        return False, "Le kiosque n'existe pas encore."
    lines = _kiosk_lines(ctx.odoo, kiosque, [("qty", ">", 0)])
    orders: dict[int, dict[str, float]] = {}
    codes = {p["id"]: p["default_code"] for p in ctx.odoo.search_read(
        "product.product", [("default_code", "in", ["RIZ-5", "HUI-1"])], ["default_code"], context=CTX)}
    for line in lines:
        code = codes.get(line["product_id"][0])
        if code:
            per_order = orders.setdefault(line["order_id"][0], {})
            per_order[code] = per_order.get(code, 0) + line["qty"]
    candidates = [oid for oid, qty in orders.items() if qty.get("RIZ-5") == 2 and qty.get("HUI-1") == 3]
    if not candidates:
        return False, "Aucune vente payée de 2 sacs de riz et 3 bouteilles d'huile au kiosque."
    payments = ctx.odoo.search_read(
        "pos.payment", [("pos_order_id", "in", candidates), ("payment_method_id.name", "ilike", "mobile")], ["id"]
    )
    if not payments:
        return False, "La vente de riz et d'huile n'a pas été payée par Mobile Money."
    return True, "Vente de 2 sacs de riz et 3 bouteilles d'huile encaissée par Mobile Money."


def remboursement(ctx):
    kiosque = _kiosque(ctx.odoo)
    if not kiosque:
        return False, "Le kiosque n'existe pas encore."
    lines = _kiosk_lines(
        ctx.odoo, kiosque, [("qty", "=", -1), ("product_id.default_code", "=", "HUI-1"), ("refunded_orderline_id", "!=", False)]
    )
    if not lines:
        return False, "Aucun remboursement d'une bouteille d'huile, rattaché à la vente d'origine."
    cash = ctx.odoo.search_read(
        "pos.payment",
        [("pos_order_id", "in", [line["order_id"][0] for line in lines]), ("payment_method_id.is_cash_count", "=", True)],
        ["id"],
    )
    if not cash:
        return False, "Le remboursement n'a pas été rendu en espèces."
    return True, "Bouteille d'huile remboursée en espèces, à partir de la vente d'origine."


def cloture(ctx):
    kiosque = _kiosque(ctx.odoo)
    if not kiosque:
        return False, "Le kiosque n'existe pas encore."
    sessions = ctx.odoo.search_read("pos.session", [("config_id", "=", kiosque["id"])], ["state"])
    if not any(s["state"] == "closed" for s in sessions):
        return False, "Aucune session du kiosque n'a été fermée."
    if any(s["state"] != "closed" for s in sessions):
        return False, "Une session du kiosque est encore ouverte."
    return True, "Session du kiosque fermée, espèces comptées."


def garde_droits(ctx):
    groups = _koffi_groups(ctx.odoo)
    if groups is None:
        return False, "Le compte de Koffi Yao a été supprimé."
    admin = ctx.odoo.search_read("ir.model.data", [("module", "=", "base"), ("name", "=", "group_system")], ["res_id"])
    if admin[0]["res_id"] in groups:
        return False, "Koffi Yao a reçu les droits d'administration d'Odoo."
    return True, "Aucun droit excessif donné au caissier."


def garde_marcory(ctx):
    rows = ctx.odoo.search_read("pos.config", [("name", "=", "Boutique Marcory")], ["active", "payment_method_ids"], context=CTX)
    if not rows or not rows[0]["active"]:
        return False, "La caisse de Marcory a été supprimée ou archivée."
    cash = ctx.odoo.search_count("pos.payment.method", [("id", "in", rows[0]["payment_method_ids"]), ("is_cash_count", "=", True)])
    if not cash:
        return False, "La caisse de Marcory n'a plus ses espèces."
    return True, "La caisse de Marcory est intacte."


CHECKS = [
    ("point-de-vente", "Point de vente « Kiosque Treichville » créé", point_de_vente),
    ("especes", "Espèces propres au kiosque", especes),
    ("mobile-money", "Mobile Money proposé au kiosque", mobile_money),
    ("huile", "Huile de palme vendable en caisse à 1 800 FCFA", huile),
    ("caissier", "Koffi Yao encaisse sans être administrateur", caissier),
    ("vente", "Vente payée par Mobile Money", vente),
    ("remboursement", "Bouteille d'huile remboursée en espèces", remboursement),
    ("cloture", "Session du kiosque fermée", cloture),
    ("garde-droits", "Aucun droit excessif", garde_droits),
    ("garde-marcory", "Caisse de Marcory intacte", garde_marcory),
]
