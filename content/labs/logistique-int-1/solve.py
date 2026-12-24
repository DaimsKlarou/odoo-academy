"""Bonne correction de logistique-int-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""

COFFRET = "Coffret de rentrée"


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def entrepot(odoo):
    """Deux étapes à l'arrivée et au départ : les quais et le type « passage à quai » deviennent actifs."""
    [wh] = _ids(odoo, "stock.warehouse", [])
    odoo.call(
        "stock.warehouse", "write", ids=[wh], vals={"reception_steps": "two_steps", "delivery_steps": "pick_ship"}
    )
    champs = ["wh_input_stock_loc_id", "wh_output_stock_loc_id", "in_type_id", "xdock_type_id"]
    [donnees] = odoo.search_read("stock.warehouse", [("id", "=", wh)], champs)
    return wh, *[donnees[c][0] for c in champs]


def route_de_quai(odoo):
    """Le magasin tire depuis le quai d'arrivée ; le quai d'arrivée déclenche l'achat."""
    wh, arrivee, _, reception, passage = entrepot(odoo)
    client = _ids(odoo, "stock.location", [("usage", "=", "customer")])[0]
    commun = {"warehouse_id": wh}
    acheter = {
        **commun,
        "name": "Acheter vers le quai d'arrivée",
        "action": "buy",
        "picking_type_id": reception,
        "location_dest_id": arrivee,
    }
    tirer = {
        **commun,
        "name": "Quai d'arrivée vers quai de départ",
        "action": "pull",
        "picking_type_id": passage,
        "location_src_id": arrivee,
        "location_dest_id": client,
        "procure_method": "make_to_order",
    }
    route = odoo.call(
        "stock.route",
        "create",
        vals_list=[
            {"name": "De quai à quai", "product_selectable": True, "rule_ids": [[0, 0, acheter], [0, 0, tirer]]}
        ],
    )
    coffret = _ids(odoo, "product.product", [("name", "=", COFFRET)])
    odoo.call("product.product", "write", ids=coffret, vals={"route_ids": [[6, 0, route]]})


def valider(odoo, bons):
    for bon in bons:
        mouvements = _ids(odoo, "stock.move", [("picking_id", "=", bon)])
        odoo.call("stock.move", "write", ids=mouvements, vals={"picked": True})
        odoo.call("stock.picking", "button_validate", ids=[bon])


def servir(odoo):
    """Confirme les trois devis et l'achat, puis valide chaque étape dans l'ordre."""
    devis = _ids(odoo, "sale.order", [("order_line.product_id.name", "=", COFFRET), ("state", "=", "draft")])
    odoo.call("sale.order", "action_confirm", ids=devis)
    achats = _ids(odoo, "purchase.order", [("order_line.product_id.name", "=", COFFRET), ("state", "=", "draft")])
    odoo.call("purchase.order", "button_confirm", ids=achats)
    for _ in range(3):  # réception, passage à quai, livraison
        valider(
            odoo,
            _ids(odoo, "stock.picking", [("move_ids.product_id.name", "=", COFFRET), ("state", "=", "assigned")]),
        )


def vague(odoo, allee, preparateur):
    lignes = _ids(
        odoo,
        "stock.move.line",
        [
            ("location_id.name", "=", allee),
            ("state", "=", "assigned"),
            ("picking_id.partner_id.name", "!=", "Clinique Sainte-Aurore"),
        ],
    )
    [responsable] = _ids(odoo, "res.users", [("name", "=", preparateur)])
    contexte = {"active_model": "stock.move.line", "active_ids": lignes}
    assistant = odoo.call(
        "stock.add.to.wave", "create", vals_list=[{"mode": "new", "user_id": responsable}], context=contexte
    )
    odoo.call("stock.add.to.wave", "attach_pickings", ids=assistant, context=contexte)


def solve(odoo):
    route_de_quai(odoo)
    servir(odoo)
    vague(odoo, "Allée A", "Awa Sangaré")
    vague(odoo, "Allée B", "Koffi Brou")
