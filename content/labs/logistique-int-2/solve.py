"""Bonne correction de logistique-int-2 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def valider(odoo, bon):
    mouvements = _ids(odoo, "stock.move", [("picking_id", "=", bon)])
    odoo.call("stock.move", "write", ids=mouvements, vals={"picked": True})
    odoo.call("stock.picking", "button_validate", ids=[bon])


def retourner(odoo, bon):
    """Bouton Retour d'un bon terminé, pour toutes ses quantités, puis validation du retour."""
    contexte = {"active_id": bon, "active_ids": [bon], "active_model": "stock.picking"}
    assistant = odoo.call("stock.return.picking", "create", vals_list=[{}], context=contexte)
    action = odoo.call("stock.return.picking", "action_create_returns_all", ids=assistant, context=contexte)
    valider(odoo, action["res_id"])


def livraisons(odoo, client, article):
    return _ids(
        odoo,
        "stock.picking",
        [
            ("partner_id.name", "=", client),
            ("move_ids.product_id.name", "=", article),
            ("state", "=", "done"),
            ("picking_type_code", "=", "outgoing"),
        ],
    )


def lait(odoo):
    retourner(odoo, livraisons(odoo, "Salon Tresses et Perles", "Lait de corps karité 400 ml")[-1])


def savon(odoo):
    [reception] = _ids(
        odoo,
        "stock.picking",
        [("move_ids.product_id.name", "=", "Savon noir 250 g"), ("picking_type_code", "=", "incoming")],
    )
    odoo.call("stock.picking", "action_toggle_is_locked", ids=[reception])
    lignes = _ids(odoo, "stock.move.line", [("picking_id", "=", reception)])
    odoo.call("stock.move.line", "write", ids=lignes, vals={"quantity": 240})


def cremes(odoo):
    [bon] = livraisons(odoo, "Institut Belle Étoile", "Crème visage 50 ml")
    retourner(odoo, bon)
    [ligne] = odoo.search_read(
        "sale.order.line",
        [("product_id.name", "=", "Crème visage 50 ml"), ("order_id.partner_id.name", "=", "Institut Belle Étoile")],
        ["order_id"],
    )
    [creme] = _ids(odoo, "product.product", [("name", "=", "Crème visage 100 ml")])
    commande = ligne["order_id"][0]
    odoo.call(
        "sale.order.line", "create", vals_list=[{"order_id": commande, "product_id": creme, "product_uom_qty": 36}]
    )
    [nouveau] = _ids(
        odoo,
        "stock.picking",
        [("sale_id", "=", commande), ("move_ids.product_id", "=", creme), ("state", "!=", "done")],
    )
    valider(odoo, nouveau)


def huile(odoo):
    lignes = _ids(
        odoo,
        "stock.move.line",
        [
            ("product_id.name", "=", "Huile de coco 200 ml"),
            ("is_inventory", "=", True),
            ("reference", "ilike", "12/10"),
        ],
    )
    odoo.call("stock.move.line", "action_revert_inventory", ids=lignes)


def ajuster(odoo, article, quantite, motif):
    quants = _ids(odoo, "stock.quant", [("product_id.name", "=", article), ("location_id.usage", "=", "internal")])
    odoo.call(
        "stock.quant", "write", ids=quants, vals={"inventory_quantity": quantite}, context={"inventory_mode": True}
    )
    assistant = odoo.call(
        "stock.inventory.adjustment.name",
        "create",
        vals_list=[{"quant_ids": [[6, 0, quants]], "inventory_adjustment_name": motif}],
    )
    odoo.call("stock.inventory.adjustment.name", "action_apply", ids=assistant)


def solve(odoo):
    lait(odoo)
    savon(odoo)
    cremes(odoo)
    huile(odoo)
    ajuster(odoo, "Parfum d'intérieur 100 ml", 30, "Comptage du 14/11/2026, écart inexpliqué")
