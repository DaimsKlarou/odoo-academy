"""Bonne correction de usine-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _id(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], order="id", limit=1)[0]["id"]


def _article(odoo, code):
    return _id(odoo, "product.product", [("default_code", "=", code)])


def _terminer(odoo, mouvements, quantites):
    """Saisit les quantités réelles sur des mouvements de stock."""
    for mouvement in odoo.search_read("stock.move", mouvements, ["product_id", "product_uom_qty"]):
        quantite = quantites.get(mouvement["product_id"][0], mouvement["product_uom_qty"])
        odoo.call("stock.move", "write", ids=[mouvement["id"]], vals={"quantity": quantite, "picked": True})


def solve(odoo):
    reglages = odoo.call("res.config.settings", "create", vals_list=[{"group_mrp_byproducts": True}])
    odoo.call("res.config.settings", "execute", ids=reglages)

    tourteau, coque = _article(odoo, "TOURTEAU"), _article(odoo, "COQUE")
    bom = _id(odoo, "mrp.bom", [("product_tmpl_id.default_code", "=", "BEURRE")])
    lignes = [
        [0, 0, {"product_id": tourteau, "product_qty": 430, "cost_share": 18}],
        [0, 0, {"product_id": coque, "product_qty": 120, "cost_share": 1}],
    ]
    odoo.call("mrp.bom", "write", ids=[bom], vals={"byproduct_ids": lignes})

    plages = [(str(jour), debut) for jour in range(5) for debut in (6, 14)]
    presences = [
        [0, 0, {"name": "Équipe", "dayofweek": jour, "hour_from": debut, "hour_to": debut + 8,
                "day_period": "morning" if debut < 12 else "afternoon"}]
        for jour, debut in plages
    ]
    samedi = {"name": "Samedi", "dayofweek": "5", "hour_from": 6, "hour_to": 12, "day_period": "morning"}
    valeurs = {"name": "Presse, deux équipes", "attendance_ids": [[5, 0, 0], *presences, [0, 0, samedi]]}
    calendrier = odoo.call("resource.calendar", "create", vals_list=[valeurs])
    presse = _id(odoo, "mrp.workcenter", [("code", "=", "PRESSE")])
    odoo.call("mrp.workcenter", "write", ids=[presse], vals={"resource_calendar_id": calendrier[0]})

    ordre = _id(odoo, "mrp.production", [("origin", "=", "Lot 1")])
    odoo.call("mrp.production", "action_update_bom", ids=[ordre])
    travail = _id(odoo, "mrp.workorder", [("production_id", "=", ordre)])
    odoo.call("mrp.workorder", "write", ids=[travail], vals={"duration": 540})
    odoo.call("mrp.production", "write", ids=[ordre], vals={"qty_producing": 740})
    _terminer(odoo, [("raw_material_production_id", "=", ordre)], {})
    sorties = [("production_id", "=", ordre), ("product_id", "in", [tourteau, coque])]
    _terminer(odoo, sorties, {tourteau: 850, coque: 240})
    odoo.call("mrp.production", "button_mark_done", ids=[ordre])

    carton = odoo.search_read(
        "product.product", [("default_code", "=", "BEURRE-25")], ["product_tmpl_id", "uom_id"]
    )[0]
    banco = _id(odoo, "res.partner", [("name", "=", "Conditionnement du Banco")])
    composants = [
        [0, 0, {"product_id": _article(odoo, "BEURRE"), "product_qty": 25}],
        [0, 0, {"product_id": _article(odoo, "CART-VIDE"), "product_qty": 1}],
    ]
    modele = carton["product_tmpl_id"][0]
    odoo.call(
        "mrp.bom",
        "create",
        vals_list=[{"product_tmpl_id": modele, "type": "subcontract", "subcontractor_ids": [[6, 0, [banco]]],
                    "bom_line_ids": composants}],
    )
    tarif = {"partner_id": banco, "product_tmpl_id": modele, "price": 1500}
    odoo.call("product.supplierinfo", "create", vals_list=[tarif])
    ligne = {"product_id": carton["id"], "product_qty": 20, "price_unit": 1500}
    commande = odoo.call(
        "purchase.order", "create", vals_list=[{"partner_id": banco, "order_line": [[0, 0, ligne]]}]
    )
    odoo.call("purchase.order", "button_confirm", ids=commande)

    envoi = _id(odoo, "stock.picking", [("partner_id", "=", banco), ("picking_type_id.code", "=", "internal")])
    odoo.call("stock.picking", "action_assign", ids=[envoi])
    _terminer(odoo, [("picking_id", "=", envoi)], {})
    odoo.call("stock.picking", "button_validate", ids=[envoi])
