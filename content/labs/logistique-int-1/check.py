"""Correcteur du lab logistique-int-1 (exécuté par l'API, hors du lab).

Coffrets : 40 + 35 + 25 = 100, achetés, passés de quai à quai et livrés sans entrer dans le stock. Commandes courantes :
une vague par allée (A pour Awa, B pour Koffi), sans la Clinique Sainte-Aurore.
"""

COFFRET = "Coffret de rentrée"
MAGASINS = {"Magasin Port-Bouët": 40, "Magasin Abobo": 35, "Magasin Bingerville": 25}
COURANTS = ["Huile végétale 5 L", "Riz parfumé 5 kg", "Savon de ménage, carton", "Eau de Javel, carton"]
CLINIQUE = "Clinique Sainte-Aurore"
# Quantités à prélever pour les cinq commandes courantes, hors clinique.
PAR_ALLEE = {"Allée A": 82, "Allée B": 43}
PREPARATEURS = {"Allée A": "Awa Sangaré", "Allée B": "Koffi Brou"}


def _coffrets_faits(ctx):
    """Mouvements terminés du coffret."""
    return ctx.odoo.search_read(
        "stock.move",
        [("product_id.name", "=", COFFRET), ("state", "=", "done")],
        ["quantity", "location_usage", "location_dest_usage", "move_orig_ids", "rule_id", "picking_id"],
    )


def _hors_quai(ctx):
    """Lignes de coffret passées par le stock ou un rayon."""
    entrepots = ctx.odoo.search_read("stock.warehouse", [], ["lot_stock_id"])
    rayons = [e["lot_stock_id"][0] for e in entrepots]
    return ctx.odoo.search_read(
        "stock.move.line",
        [
            ("product_id.name", "=", COFFRET),
            ("state", "=", "done"),
            "|",
            ("location_id", "child_of", rayons),
            ("location_dest_id", "child_of", rayons),
        ],
        ["id"],
    )


def magasins(ctx):
    lignes = ctx.odoo.search_read(
        "sale.order.line",
        [("product_id.name", "=", COFFRET), ("order_id.state", "=", "sale")],
        ["order_id", "qty_delivered", "order_partner_id"],
    )
    livres = {}
    for ligne in lignes:
        nom = ligne["order_partner_id"][1]
        livres[nom] = livres.get(nom, 0) + round(ligne["qty_delivered"])
    for nom, quantite in MAGASINS.items():
        if livres.get(nom, 0) != quantite:
            return False, f"{nom} : {livres.get(nom, 0)} coffret(s) livré(s) sur {quantite} d'après sa commande."
    return True, "Les trois magasins ont reçu leurs 100 coffrets."


def quai(ctx):
    faits = _coffrets_faits(ctx)
    if not any(m["location_usage"] == "supplier" for m in faits):
        return False, "Aucun coffret n'a encore été reçu du fournisseur."
    if _hors_quai(ctx):
        return False, "Des coffrets sont passés par le stock : le directeur ne voulait pas en voir dans les rayons."
    internes = [m for m in faits if m["location_usage"] == m["location_dest_usage"] == "internal"]
    if round(sum(m["quantity"] for m in internes)) != 100:
        return False, "On ne voit pas les 100 coffrets passer du quai d'arrivée au quai de départ."
    return True, "100 coffrets passés d'un quai à l'autre, aucun en rayon."


def _routes(ctx, articles):
    """Routes choisies sur les articles ou leur catégorie."""
    produits = ctx.odoo.search_read("product.product", [("name", "in", articles)], ["route_ids", "categ_id"])
    routes = {r for p in produits for r in p["route_ids"]}
    categories = [p["categ_id"][0] for p in produits if p["categ_id"]]
    if categories:
        for c in ctx.odoo.search_read("product.category", [("id", "in", categories)], ["total_route_ids"]):
            routes |= set(c["total_route_ids"])
    return routes


def _routes_de_quai(ctx):
    """Routes dont une règle a créé un passage de quai à quai du coffret."""
    regles = [
        m["rule_id"][0]
        for m in _coffrets_faits(ctx)
        if m["rule_id"] and m["location_usage"] == m["location_dest_usage"] == "internal"
    ]
    if not regles:
        return set()
    return {r["route_id"][0] for r in ctx.odoo.search_read("stock.rule", [("id", "in", regles)], ["route_id"])}


def enchainement(ctx):
    mouvements = {m["id"]: m for m in _coffrets_faits(ctx)}
    departs = [m for m in mouvements.values() if m["location_dest_usage"] == "customer"]
    if not departs:
        return False, "Aucun coffret n'est encore parti chez un magasin."
    for depart in departs:
        vus, a_voir = set(), [depart["id"]]
        while a_voir:
            courant = a_voir.pop()
            if courant not in vus and courant in mouvements:
                vus.add(courant)
                a_voir += mouvements[courant]["move_orig_ids"]
        if not any(mouvements[i]["location_usage"] == "supplier" for i in vus):
            return False, "Une livraison de coffrets n'est reliée à aucune réception : elle a été faite à la main."
    if not _routes_de_quai(ctx) & _routes(ctx, [COFFRET]):
        return False, "La prochaine commande de coffrets ne suivrait pas ce chemin : rien ne l'attache à l'article."
    return True, "Achat, passage à quai et livraison s'enchaînent depuis la commande du magasin."


def _lignes_courantes(ctx):
    lignes = ctx.odoo.search_read(
        "stock.move.line",
        [
            ("product_id.name", "in", COURANTS),
            ("picking_id.picking_type_code", "=", "outgoing"),
            ("state", "!=", "cancel"),
        ],
        ["picking_id", "batch_id", "location_id", "quantity_product_uom", "state", "picking_partner_id"],
    )
    for ligne in lignes:
        ligne["allee"] = ligne["location_id"][1].rsplit("/", 1)[-1]
        ligne["clinique"] = bool(ligne["picking_partner_id"]) and ligne["picking_partner_id"][1] == CLINIQUE
    return lignes


def _vague(ctx, allee):
    lignes = [x for x in _lignes_courantes(ctx) if not x["clinique"] and x["allee"] == allee]
    if any(not x["batch_id"] for x in lignes):
        return False, f"Des articles de l'{allee} ne sont dans aucune liste de travail."
    listes = {x["batch_id"][0] for x in lignes}
    if len(listes) != 1:
        return False, f"L'{allee} est répartie sur {len(listes)} listes de travail : il en faut une seule."
    toutes = [x for x in _lignes_courantes(ctx) if x["batch_id"] and x["batch_id"][0] in listes]
    if any(x["allee"] != allee for x in toutes):
        return False, f"La liste de l'{allee} envoie le préparateur dans l'autre allée."
    [liste] = ctx.odoo.search_read("stock.picking.batch", [("id", "in", list(listes))], ["state", "user_id"])
    if not liste["user_id"] or liste["user_id"][1] != PREPARATEURS[allee]:
        return False, f"La liste de l'{allee} n'est pas au nom du bon préparateur."
    if liste["state"] != "in_progress":
        return False, f"La liste de l'{allee} n'est pas lancée, ou elle est déjà terminée."
    if round(sum(x["quantity_product_uom"] for x in lignes)) != PAR_ALLEE[allee]:
        return False, f"Les quantités à prélever dans l'{allee} ne sont plus celles des commandes."
    return True, f"Une seule liste pour l'{allee}, au nom de {PREPARATEURS[allee]}."


def vague_a(ctx):
    return _vague(ctx, "Allée A")


def vague_b(ctx):
    return _vague(ctx, "Allée B")


def clinique(ctx):
    lignes = [x for x in _lignes_courantes(ctx) if x["clinique"]]
    if round(sum(x["quantity_product_uom"] for x in lignes)) != 10 or len({x["picking_id"][0] for x in lignes}) != 1:
        return False, "Le bon de la Clinique Sainte-Aurore a été modifié ou coupé en deux."
    if any(x["batch_id"] for x in lignes):
        return False, "Le bon urgent de la Clinique Sainte-Aurore est mélangé aux autres."
    return True, "Le bon de la clinique part seul."


def autres_articles(ctx):
    if _routes_de_quai(ctx) & _routes(ctx, COURANTS):
        return False, "Les articles courants suivraient aussi le chemin des coffrets, sans passer par le stock."
    return True, "Les articles courants passent toujours par le stock."


CHECKS = [
    ("magasins", "Les trois magasins sont servis", magasins),
    ("quai", "Du quai d'arrivée au quai de départ, sans stockage", quai),
    ("enchainement", "La commande du magasin déclenche tout", enchainement),
    ("vague-a", "Allée A : une seule liste, pour Awa", vague_a),
    ("vague-b", "Allée B : une seule liste, pour Koffi", vague_b),
    ("garde-clinique", "La livraison urgente part seule", clinique),
    ("garde-courants", "Les autres articles passent par le stock", autres_articles),
]
