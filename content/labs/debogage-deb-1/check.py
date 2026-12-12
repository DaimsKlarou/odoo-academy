"""Correcteur du lab debogage-deb-1 (exécuté par l'API, hors du lab).

Chaque vérification reproduit la panne comme un utilisateur : elle crée un devis de contrôle, tente de le
confirmer ou lance l'action « Calculer la marge », puis supprime ses données de contrôle (le lab de l'apprenant
reste propre). Les « garde- » empêchent de « réparer » en désactivant ou en supprimant les contrôles de l'ancien prestataire.
"""

from app.labs.odoo_client import OdooError


def _partner(odoo):
    return odoo.search_read("res.partner", [("name", "=", "BTP Cocody SARL")], ["id"], limit=1)[0]["id"]


def _product(odoo):
    vals = {"name": "Produit de contrôle (correcteur)", "type": "consu", "list_price": 1000, "standard_price": 600}
    return odoo.call("product.product", "create", vals_list=[vals])[0]


def _order(odoo, partner, product=None, qty=1):
    vals = {"partner_id": partner}
    if product:
        vals["order_line"] = [(0, 0, {"product_id": product, "product_uom_qty": qty})]
    return odoo.call("sale.order", "create", vals_list=[vals])[0]


def _cleanup(odoo, orders, product):
    """Supprime les données de contrôle, au mieux : un échec ici ne doit jamais fausser le résultat."""
    for order in orders:
        for method, kwargs in (("action_cancel", {"context": {"disable_cancel_warning": True}}), ("unlink", {})):
            try:
                odoo.call("sale.order", method, ids=[order], **kwargs)
            except OdooError:
                pass
    try:
        odoo.call("product.product", "unlink", ids=[product])
    except OdooError:
        odoo.call("product.product", "write", ids=[product], vals={"active": False})


def _margin_action(odoo):
    rows = odoo.search_read(
        "ir.actions.server", [("name", "ilike", "marge"), ("model_id.model", "=", "sale.order")], ["id"], limit=1
    )
    return rows[0]["id"] if rows else None


def confirmation_possible(ctx):
    odoo = ctx.odoo
    product = _product(odoo)
    orders = []
    try:
        order = _order(odoo, _partner(odoo), product)
        orders.append(order)
        try:
            odoo.call("sale.order", "action_confirm", ids=[order])
        except OdooError:
            return False, "Confirmer un devis provoque toujours une erreur : cherchez la cause dans le journal du serveur."
        state = odoo.search_read("sale.order", [("id", "=", order)], ["state"])[0]["state"]
        if state != "sale":
            return False, "Le devis ne passe pas à l'état « Commande de vente » après confirmation."
        return True, "Un devis se confirme normalement."
    finally:
        _cleanup(odoo, orders, product)


def marge_calculable(ctx):
    odoo = ctx.odoo
    action = _margin_action(odoo)
    if not action:
        return False, "L'action « Calculer la marge » est introuvable."
    product = _product(odoo)
    partner = _partner(odoo)
    orders = []
    try:
        for label, with_lines in (("un devis sans ligne", False), ("un devis avec lignes", True)):
            order = _order(odoo, partner, product if with_lines else None, qty=2)
            orders.append(order)
            context = {"active_model": "sale.order", "active_id": order, "active_ids": [order]}
            try:
                odoo.call("ir.actions.server", "run", ids=[action], context=context)
            except OdooError:
                return False, f"« Calculer la marge » plante encore sur {label}."
        # Devis avec lignes : 2 × 1000 de vente pour 2 × 600 de coût = 40 % de marge, annoncée dans le suivi.
        messages = odoo.search_read(
            "mail.message",
            [("model", "=", "sale.order"), ("res_id", "=", orders[1]), ("body", "ilike", "marge")],
            ["body"],
        )
        if not any("40" in (m["body"] or "") for m in messages):
            return False, "Sur un devis avec lignes, la marge (40 %) n'est plus annoncée dans le suivi de la commande."
        return True, "« Calculer la marge » fonctionne sur tous les devis, vides ou non."
    finally:
        _cleanup(odoo, orders, product)


def alerte_conservee(ctx):
    rules = ctx.odoo.search_read(
        "base.automation",
        [("name", "ilike", "plafond"), ("model_id.model", "=", "sale.order")],
        ["active", "action_server_ids"],
    )
    if not rules or not rules[0]["active"] or not rules[0]["action_server_ids"]:
        return False, "L'alerte de plafond de crédit a été désactivée ou supprimée : la direction veut la conserver."
    return True, "L'alerte de plafond de crédit est toujours en place."


def marge_conservee(ctx):
    if not _margin_action(ctx.odoo):
        return False, "L'action « Calculer la marge » a été supprimée : il fallait la corriger."
    return True, "L'action « Calculer la marge » existe toujours."


CHECKS = [
    ("confirmation", "Confirmer un devis fonctionne", confirmation_possible),
    ("marge", "« Calculer la marge » ne plante plus", marge_calculable),
    ("garde-alerte", "Alerte de plafond de crédit conservée", alerte_conservee),
    ("garde-marge", "Action « Calculer la marge » conservée", marge_conservee),
]
