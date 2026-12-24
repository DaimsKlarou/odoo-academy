"""Correcteur du lab logistique-int-2 (exécuté par l'API, hors du lab).

Écarts au 14/11/2026 (théorique → réel) et causes : lait 264 → 288 (livraison validée deux fois), savon 64 → 280
(240 pièces reçues, 24 saisies), crèmes 74 → 110 et 90 → 54 (références échangées), huile 80 → 130 (ajustement du
12/10 puis validation tardive), parfum 33 → 30 (sans trace), gel 80 → 80 (30 sont réservés, rien ne manque).
"""

LAIT, SAVON = "Lait de corps karité 400 ml", "Savon noir 250 g"
CREME50, CREME100 = "Crème visage 50 ml", "Crème visage 100 ml"
HUILE, PARFUM, GEL = "Huile de coco 200 ml", "Parfum d'intérieur 100 ml", "Gel douche 500 ml"
REPRISE = {LAIT: 300, SAVON: 90, CREME50: 150, CREME100: 120, HUILE: 200, PARFUM: 48, GEL: 80}


def _stock(ctx, article):
    quants = ctx.odoo.search_read(
        "stock.quant", [("product_id.name", "=", article), ("location_id.usage", "=", "internal")], ["quantity"]
    )
    return round(sum(q["quantity"] for q in quants))


def _ajustements(ctx, article):
    """Ajustements d'inventaire terminés : [(référence, quantité signée)]."""
    lignes = ctx.odoo.search_read(
        "stock.move.line",
        [("product_id.name", "=", article), ("state", "=", "done"), ("is_inventory", "=", True)],
        ["reference", "quantity_product_uom", "location_dest_usage"],
        order="id",
    )
    return [
        (x["reference"] or "", round(x["quantity_product_uom"]) * (1 if x["location_dest_usage"] == "internal" else -1))
        for x in lignes
    ]


def _net(ctx, article):
    """Total des ajustements, hors reprise de stock du 01/09."""
    return sum(q for _, q in _ajustements(ctx, article)) - REPRISE[article]


def _chez(ctx, client, article):
    """Quantité réellement sortie vers un client, retours déduits."""
    total = 0
    for sens, signe in (("location_dest_usage", 1), ("location_usage", -1)):
        lignes = ctx.odoo.search_read(
            "stock.move.line",
            [
                ("product_id.name", "=", article),
                ("state", "=", "done"),
                (sens, "=", "customer"),
                ("picking_id.partner_id.commercial_partner_id.name", "=", client),
            ],
            ["quantity_product_uom"],
        )
        total += signe * sum(x["quantity_product_uom"] for x in lignes)
    return round(total)


def lait(ctx):
    lignes = ctx.odoo.search_read(
        "sale.order.line",
        [("product_id.name", "=", LAIT), ("order_id.partner_id.name", "=", "Salon Tresses et Perles")],
        ["qty_delivered"],
    )
    if round(sum(x["qty_delivered"] for x in lignes)) != 24:
        return False, "La commande du Salon Tresses et Perles n'annonce pas la quantité que le client a signée."
    if _stock(ctx, LAIT) != 288:
        return False, "La commande est juste, mais le stock de lait ne correspond pas encore au comptage."
    return True, "24 pièces livrées une seule fois, 288 en rayon."


def savon(ctx):
    lignes = ctx.odoo.search_read("purchase.order.line", [("product_id.name", "=", SAVON)], ["qty_received"])
    if round(sum(x["qty_received"] for x in lignes)) != 240:
        return False, "La commande d'achat du savon n'annonce pas la quantité écrite sur le bordereau du fournisseur."
    if _stock(ctx, SAVON) != 280:
        return False, "La commande d'achat est juste, mais le stock de savon ne correspond pas encore au comptage."
    return True, "240 pièces reçues sur la commande d'achat, 280 en rayon."


def cremes(ctx):
    client = "Institut Belle Étoile"
    if _chez(ctx, client, CREME50) != 0:
        return False, "Odoo affirme toujours que l'Institut Belle Étoile a reçu des crèmes de 50 ml."
    if _chez(ctx, client, CREME100) != 66:
        return False, "Le total des crèmes de 100 ml livrées à l'Institut Belle Étoile n'est pas celui qu'il a en main."
    if (_stock(ctx, CREME50), _stock(ctx, CREME100)) != (110, 54):
        return False, "Les livraisons sont justes, mais le stock des crèmes ne correspond pas encore au comptage."
    return True, "Le client a 66 crèmes de 100 ml et aucune de 50 ml : les deux stocks sont justes."


def huile(ctx):
    if _chez(ctx, "Hôtel des Filaos", HUILE) != 50:
        return False, "L'Hôtel des Filaos a bien reçu 50 huiles : cette livraison ne devait pas changer."
    if _net(ctx, HUILE) != 0:
        return False, "Un ajustement d'inventaire fait toujours double emploi avec un bon de livraison."
    if any("12/10" not in motif for motif, _ in _ajustements(ctx, HUILE)[1:]):
        return False, "Le motif d'un ajustement de l'huile ne dit pas quel comptage est en cause."
    if _stock(ctx, HUILE) != 130:
        return False, "Le stock d'huile ne correspond pas encore au comptage."
    return True, "L'ajustement du 12/10 est annulé, la livraison reste : 130 en rayon."


def parfum(ctx):
    if _stock(ctx, PARFUM) != 30:
        return False, "Le stock de parfum ne correspond pas encore au comptage."
    if _net(ctx, PARFUM) != -3:
        return False, "Aucun document n'explique cet écart : il se constate, il ne s'habille pas en livraison ou rebut."
    if not any("14/11" in motif for motif, _ in _ajustements(ctx, PARFUM)[1:]):
        return False, "Le motif de l'ajustement ne dit pas quel comptage le justifie."
    return True, "3 pièces manquantes constatées, avec la date du comptage."


def sans_ajustement(ctx):
    fautifs = [a for a in (LAIT, SAVON, CREME50, CREME100, GEL) if _net(ctx, a)]
    if fautifs:
        return False, f"Un ajustement d'inventaire masque une erreur qui a une cause : {', '.join(fautifs)}."
    return True, "Aucun ajustement ne masque une erreur expliquée."


def gel(ctx):
    bons = ctx.odoo.search_read(
        "stock.move",
        [
            ("product_id.name", "=", GEL),
            ("picking_id.partner_id.name", "=", "Hôtel des Filaos"),
            ("state", "=", "assigned"),
        ],
        ["quantity"],
    )
    if _stock(ctx, GEL) != 80 or round(sum(b["quantity"] for b in bons)) != 30:
        return False, "Le gel douche a été modifié : comparez quantité en stock et quantité réservée."
    return True, "80 gels en rayon, dont 30 réservés pour l'Hôtel des Filaos : rien ne manquait."


CHECKS = [
    ("lait", "Lait de corps : la commande et le stock sont justes", lait),
    ("savon", "Savon noir : la réception dit la vérité", savon),
    ("cremes", "Crèmes : le bon article chez le client", cremes),
    ("huile", "Huile de coco : l'erreur de comptage est annulée", huile),
    ("parfum", "Parfum : l'écart inexpliqué est constaté", parfum),
    ("garde-ajustements", "Pas d'ajustement pour une erreur expliquée", sans_ajustement),
    ("garde-gel", "Gel douche : le stock juste n'a pas bougé", gel),
]
