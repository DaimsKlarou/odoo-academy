"""Correcteur v01-m02 (exécuté par l'API, hors du lab).

Chaque problème est vérifié par son effet, avec les droits réels des commerciaux (ctx.as_user) : peu importe la
méthode retenue (groupe, règle d'accès, automatisation…), seul le comportement compte. Les devis d'essai créés pour
tester le plafond sont toujours annulés puis supprimés, pour ne pas fausser l'encours du client.
Coût moyen attendu du riz : (100 × 14 000 + 300 × 15 000) / 400 = 14 750 F.
"""

from app.labs.odoo_client import OdooError

AVCO_RIZ = 14_750
PLAFOND = "3 000 000 F"


def _one(odoo, model, domain):
    rows = odoo.search_read(model, domain, ["id"], limit=1)
    return rows[0]["id"] if rows else None


def _f(amount):
    return f"{amount:,.0f}".replace(",", " ")


def _drop(admin, order):
    """Annule puis supprime un devis d'essai, quel que soit son état."""
    rows = admin.search_read("sale.order", [("id", "=", order)], ["state"])
    if not rows:
        return
    if rows[0]["state"] != "cancel":
        admin.call("sale.order", "action_cancel", ids=[order], context={"disable_cancel_warning": True})
    admin.call("sale.order", "unlink", ids=[order])


def _line(product, qty):
    return {"product_id": product, "product_uom_qty": qty}


def _confirms(client, admin, partner, product, qty):
    """Vrai si `client` (avec ses propres droits) peut créer puis confirmer cette commande."""
    try:
        order = client.call(
            "sale.order",
            "create",
            vals_list=[{"partner_id": partner, "order_line": [(0, 0, _line(product, qty))]}],
        )[0]
    except OdooError:
        return False
    try:
        client.call("sale.order", "action_confirm", ids=[order])
        return True
    except OdooError:
        return False
    finally:
        _drop(admin, order)


def plafond_bloquant(ctx):
    abobo = _one(ctx.odoo, "res.partner", [("name", "=", "Demi-Gros Abobo")])
    huile = _one(ctx.odoo, "product.product", [("default_code", "=", "HUI-5")])
    if _confirms(ctx.as_user("k.traore"), ctx.odoo, abobo, huile, 10):
        return False, (
            f"Koffi Traoré (commercial) a pu confirmer une commande de Demi-Gros Abobo, qui dépasse pourtant son "
            f"plafond de {PLAFOND}."
        )
    if not _confirms(ctx.as_user("m.kone"), ctx.odoo, abobo, huile, 10):
        return False, "Moussa Koné, responsable commercial, ne peut plus approuver un dépassement : il doit le pouvoir."
    return True, "Au-delà du plafond, le commercial est bloqué et le responsable peut approuver."


def cout_moyen(ctx):
    riz = ctx.odoo.search_read("product.product", [("default_code", "=", "RIZ-25")], ["cost_method", "standard_price"])
    if not riz:
        return False, "Le riz parfumé (RIZ-25) a été supprimé ou recodé."
    riz = riz[0]
    if riz["cost_method"] != "average":
        return False, f"Le riz est toujours valorisé en coût « {riz['cost_method']} », pas au coût moyen pondéré."
    if abs(riz["standard_price"] - AVCO_RIZ) > 1:
        return False, (
            f"Le coût du riz vaut {_f(riz['standard_price'])} F ; le coût moyen pondéré des deux réceptions est de "
            f"{_f(AVCO_RIZ)} F le sac."
        )
    return True, f"Riz valorisé au coût moyen pondéré : {_f(AVCO_RIZ)} F le sac."


def portefeuilles_isoles(ctx):
    koffi = _one(ctx.odoo, "res.users", [("login", "=", "k.traore")])
    aya = _one(ctx.odoo, "res.users", [("login", "=", "a.yao")])
    for login, name, other, other_name in (
        ("k.traore", "Koffi", aya, "Aya"),
        ("a.yao", "Aya", koffi, "Koffi"),
    ):
        try:
            seen = ctx.as_user(login).search_count("sale.order", [("user_id", "=", other)])
        except OdooError:
            return False, f"{name} n'a plus accès aux commandes : il doit garder l'accès à son propre portefeuille."
        if seen:
            return False, f"{name} voit encore {seen} commande(s) du portefeuille de {other_name}."
    return True, "Chaque commercial ne voit plus que ses propres commandes."


def garde_vente_normale(ctx):
    mandjou = _one(ctx.odoo, "res.partner", [("name", "=", "Boutique Mandjou")])
    sucre = _one(ctx.odoo, "product.product", [("default_code", "=", "SUC-1")])
    if not _confirms(ctx.as_user("k.traore"), ctx.odoo, mandjou, sucre, 2):
        return False, "Koffi ne peut plus confirmer une petite commande d'un client sans dépassement."
    return True, "Les ventes sans dépassement restent possibles pour les commerciaux."


def garde_responsable(ctx):
    sellers = [
        _one(ctx.odoo, "res.users", [("login", "=", "k.traore")]),
        _one(ctx.odoo, "res.users", [("login", "=", "a.yao")]),
    ]
    domain = [("user_id", "in", sellers)]
    total = ctx.odoo.search_count("sale.order", domain)
    if total < 4:
        return False, "Des commandes des commerciaux ont été supprimées."
    try:
        seen = ctx.as_user("m.kone").search_count("sale.order", domain)
    except OdooError:
        seen = 0
    if seen != total:
        return False, "Moussa Koné, responsable commercial, ne voit plus toutes les commandes de l'équipe."
    return True, "Le responsable voit toujours toutes les commandes."


def garde_receptions(ctx):
    done = ctx.odoo.search_count(
        "stock.picking", [("purchase_id.partner_id.name", "=", "Rizerie du Sud"), ("state", "=", "done")]
    )
    if done < 2:
        return False, "Les réceptions de riz de la Rizerie du Sud ont été annulées ou supprimées."
    return True, "Réceptions d'achat intactes."


CHECKS = [
    ("pb-plafond", "Plafond de crédit bloquant", plafond_bloquant),
    ("pb-avco", "Coût moyen pondéré du riz", cout_moyen),
    ("pb-portefeuille", "Portefeuilles commerciaux isolés", portefeuilles_isoles),
    ("garde-vente", "Ventes normales possibles", garde_vente_normale),
    ("garde-responsable", "Responsable commercial", garde_responsable),
    ("garde-reception", "Réceptions intactes", garde_receptions),
]
