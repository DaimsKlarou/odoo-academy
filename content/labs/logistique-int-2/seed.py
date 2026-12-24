# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
# Une cause par article : livraison validée deux fois (lait), faute de frappe à la réception (savon), deux références
# échangées (crèmes), ajustement passé avant une validation tardive (huile), écart sans trace (parfum), aucun (gel).

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Cash Beauté de Blockhauss", "city": "Abidjan", "country_id": ci.id})
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821
entrepot = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1)  # noqa: F821
stock = entrepot.lot_stock_id


def dater(bon, jour, note=None):
    """Place un bon terminé, ses mouvements et son fil de discussion à la date voulue."""
    if note:
        bon.message_post(body=note, message_type="comment", subtype_xmlid="mail.mt_note")
    env.flush_all()  # noqa: F821
    for requete in (
        "UPDATE stock_picking SET date_done = %s, scheduled_date = %s WHERE id = %s",
        "UPDATE stock_move SET date = %s WHERE picking_id = %s",
        "UPDATE stock_move_line SET date = %s WHERE picking_id = %s",
        "UPDATE mail_message SET date = %s WHERE model = 'stock.picking' AND res_id = %s",
    ):
        env.cr.execute(requete, [jour] * (requete.count("%s") - 1) + [bon.id])  # noqa: F821
    env.invalidate_all()  # noqa: F821


def dater_commande(commande, jour):
    env.flush_all()  # noqa: F821
    table = commande._table
    env.cr.execute(f"UPDATE {table} SET date_order = %s WHERE id = %s", [jour, commande.id])  # noqa: F821, S608
    env.cr.execute(  # noqa: F821
        "UPDATE mail_message SET date = %s WHERE model = %s AND res_id = %s", [jour, commande._name, commande.id]
    )
    env.invalidate_all()  # noqa: F821


def comptage(article, quantite, motif, jour):
    """Ajustement d'inventaire : pose la quantité, avec son motif et sa date."""
    quant = env["stock.quant"].search([("product_id", "=", article.id), ("location_id", "=", stock.id)])  # noqa: F821
    if not quant:
        quant = env["stock.quant"].create({"product_id": article.id, "location_id": stock.id})  # noqa: F821
    quant = quant.with_context(inventory_mode=True, inventory_name=motif)
    quant.inventory_quantity = quantite
    quant.action_apply_inventory()
    lignes = env["stock.move.line"].search(  # noqa: F821
        [("product_id", "=", article.id), ("is_inventory", "=", True)], order="id desc", limit=1
    )
    env.flush_all()  # noqa: F821
    env.cr.execute("UPDATE stock_move_line SET date = %s WHERE id = %s", [jour, lignes.id])  # noqa: F821
    env.cr.execute("UPDATE stock_move SET date = %s WHERE id = %s", [jour, lignes.move_id.id])  # noqa: F821
    env.invalidate_all()  # noqa: F821


def valider(bon, quantite=None):
    if quantite is not None:
        bon.move_ids.quantity = quantite
    bon.move_ids.picked = True
    bon.with_context(skip_backorder=True, picking_ids_not_to_backorder=bon.ids).button_validate()
    assert bon.state == "done", (bon.name, bon.state)  # noqa: S101


def vente(client, jour, lignes):
    commande = env["sale.order"].create(  # noqa: F821
        {
            "partner_id": client.id,
            "order_line": [(0, 0, {"product_id": article.id, "product_uom_qty": q}) for article, q in lignes],
        }
    )
    commande.action_confirm()
    dater_commande(commande, jour)
    return commande


def livre(client, jour, *lignes, note=None):
    commande = vente(client, jour, lignes)
    bon = commande.picking_ids
    valider(bon)
    dater(bon, jour, note)
    return commande


def achat(jour, article, quantite, recu=None, note=None):
    commande = env["purchase.order"].create(  # noqa: F821
        {
            "partner_id": fournisseur.id,
            "order_line": [
                (0, 0, {"product_id": article.id, "product_qty": quantite, "price_unit": article.standard_price})
            ],
        }
    )
    commande.button_confirm()
    dater_commande(commande, jour)
    valider(commande.picking_ids, recu)
    dater(commande.picking_ids, jour, note)
    return commande


def partenaire(nom):
    return env["res.partner"].create(  # noqa: F821
        {"name": nom, "is_company": True, "city": "Abidjan", "country_id": ci.id}
    )


def article(nom, cout, prix, depart):
    produit = env["product.product"].create(  # noqa: F821
        {"name": nom, "is_storable": True, "standard_price": cout, "list_price": prix, "invoice_policy": "delivery"}
    )
    comptage(produit, depart, "Reprise de stock au 01/09/2026", "2026-09-01 08:00:00")
    return produit


fournisseur = partenaire("Laboratoire Fleur de Karité")
institut = partenaire("Institut Belle Étoile")
salon = partenaire("Salon Tresses et Perles")
superette = partenaire("Supérette du Lac Bleu")
hotel = partenaire("Hôtel des Filaos")

lait = article("Lait de corps karité 400 ml", 1200, 2000, 300)
savon = article("Savon noir 250 g", 600, 1000, 90)
creme50 = article("Crème visage 50 ml", 1500, 2500, 150)
creme100 = article("Crème visage 100 ml", 2400, 4000, 120)
huile = article("Huile de coco 200 ml", 900, 1500, 200)
parfum = article("Parfum d'intérieur 100 ml", 1800, 3000, 48)
gel = article("Gel douche 500 ml", 800, 1400, 80)

livre(superette, "2026-09-15 09:10:00", (lait, 60), (savon, 50))
livre(salon, "2026-09-22 10:20:00", (creme50, 40), (parfum, 15))
achat("2026-10-02 11:00:00", lait, 72, note="Reçu et compté : 72 pièces.")

# Huile : partie le 10, « corrigée » le 12 par un comptage, puis le bon est validé le 13.
tardive = vente(hotel, "2026-10-09 15:00:00", [(huile, 50)])
comptage(huile, 150, "Comptage du 12/10/2026", "2026-10-12 17:30:00")
valider(tardive.picking_ids)
dater(
    tardive.picking_ids,
    "2026-10-13 08:05:00",
    "Marchandise partie le samedi 10/10 avec le camion de 7 h. Bon oublié dans la cabine, validé aujourd'hui.",
)

livre(institut, "2026-10-16 09:40:00", (creme100, 30))
# Savon : 240 pièces entrées, 24 saisies, reliquat abandonné.
achat(
    "2026-10-20 14:30:00",
    savon,
    240,
    recu=24,
    note="Bordereau du fournisseur : 10 cartons de 24 pièces. Dix cartons rangés au rayon B.",
)
livre(superette, "2026-10-27 08:50:00", (huile, 20))
# Crèmes : 50 ml sur le bon, 100 ml dans les cartons.
livre(
    institut,
    "2026-10-30 10:15:00",
    (creme50, 36),
    note="Appel du client : les cartons contiennent 36 crèmes de 100 ml, pas de 50 ml. "
    "Il les garde et accepte d'être facturé en 100 ml.",
)
# Lait : le même départ validé deux fois.
double = livre(
    salon,
    "2026-11-05 09:00:00",
    (lait, 24),
    note="Bon signé par le client : 24 pièces, un seul passage du camion.",
)
second = double.picking_ids.copy()
second.action_confirm()
second.action_assign()
valider(second)
dater(second, "2026-11-06 07:45:00", "Bon retrouvé sur le bureau, validé pour mettre à jour.")

attente = vente(hotel, "2026-11-12 16:00:00", [(gel, 30)])
attente.picking_ids.action_assign()

theorique = {p.name: p.qty_available for p in (lait, savon, creme50, creme100, huile, parfum, gel)}
assert list(theorique.values()) == [264, 64, 74, 90, 80, 33, 80], theorique  # noqa: S101
assert double.order_line.qty_delivered == 48 and attente.picking_ids.state == "assigned"  # noqa: S101
env.cr.commit()  # noqa: F821
