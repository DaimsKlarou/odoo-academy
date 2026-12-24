"""Bonne correction de logistique-deb-2 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _id(odoo, model, domain):
    [row] = odoo.search_read(model, domain, ["id"])
    return row["id"]


def _creer(odoo, model, **vals):
    return odoo.call(model, "create", vals_list=[vals])[0]


def _codes(odoo):
    ancien = _id(odoo, "product.product", [("barcode", "=", "6180001000019")])
    odoo.call("product.product", "write", ids=[ancien], vals={"barcode": False, "active": False})
    for nom, code in (
        ("Cahier 200 pages", "6180001000019"),
        ("Ramette A4", "6180001000026"),
        ("Stylo bleu", "6180001000033"),
    ):
        article = _id(odoo, "product.product", [("name", "=", nom)])
        odoo.call("product.product", "write", ids=[article], vals={"barcode": code})
    [cahier] = odoo.search_read("product.product", [("name", "=", "Cahier 200 pages")], ["uom_id"])
    carton = _creer(
        odoo, "uom.uom", name="Carton de 48", relative_factor=48, relative_uom_id=cahier["uom_id"][0]
    )
    odoo.call("product.product", "write", ids=[cahier["id"]], vals={"uom_ids": [[4, carton]]})
    _creer(odoo, "product.uom", uom_id=carton, product_id=cahier["id"], barcode="6180001000040")


def _expedier(odoo, carton, palette):
    livraison = _id(odoo, "stock.picking", [("partner_id.name", "=", "Lycée du Canal")])
    mouvements = {
        m["product_id"][1]: m["id"]
        for m in odoo.search_read("stock.move", [("picking_id", "=", livraison)], ["product_id"])
    }

    def prelever(debut, oui):
        ids = [i for nom, i in mouvements.items() if debut in nom]
        odoo.call("stock.move", "write", ids=ids, vals={"picked": oui})

    def emballer(type_colis):
        odoo.call("stock.picking", "action_put_in_pack", ids=[livraison], package_type_id=type_colis)

    prelever("Cahier", True)
    emballer(carton)
    prelever("Ramette", True)
    prelever("Stylo", True)
    emballer(carton)
    emballer(palette)
    odoo.call("stock.picking", "button_validate", ids=[livraison])


def solve(odoo):
    _codes(odoo)
    livraisons = _id(odoo, "stock.picking.type", [("code", "=", "outgoing")])
    odoo.call(
        "stock.picking.type",
        "write",
        ids=[livraisons],
        vals={"restrict_scan_product": True, "barcode_allow_extra_product": False, "set_package_type": True},
    )
    reglages = odoo.call("res.config.settings", "create", vals_list=[{"group_stock_tracking_lot": True}])
    odoo.call("res.config.settings", "execute", ids=reglages)
    carton = _creer(odoo, "stock.package.type", name="Carton", sequence_code="CTN", base_weight=0.5, max_weight=30)
    palette = _creer(odoo, "stock.package.type", name="Palette", sequence_code="PAL", base_weight=15, max_weight=500)
    _expedier(odoo, carton, palette)

    def port(nom):
        return _creer(odoo, "product.product", name=nom, type="service", list_price=0, invoice_policy="order")

    car = _creer(
        odoo,
        "delivery.carrier",
        name="Car, intérieur du pays",
        delivery_type="base_on_rule",
        product_id=port("Port par car"),
        price_rule_ids=[
            [0, 0, {"sequence": 1, "variable": "weight", "operator": "<=", "max_value": 20, "list_base_price": 3000}],
            [
                0,
                0,
                {
                    "sequence": 2,
                    "variable": "weight",
                    "operator": "<=",
                    "max_value": 100,
                    "list_base_price": 1000,
                    "list_price": 150,
                    "variable_factor": "weight",
                },
            ],
        ],
    )
    _creer(
        odoo,
        "delivery.carrier",
        name="Coursier en ville",
        delivery_type="fixed",
        product_id=port("Port par coursier"),
        fixed_price=2500,
        free_over=True,
        amount=200000,
        tracking_url="https://suivi.example/colis/<shipmenttrackingnumber>",
    )

    devis = _id(odoo, "sale.order", [("partner_id.name", "=", "Collège Moderne de Daloa")])
    assistant = odoo.call("choose.delivery.carrier", "create", vals_list=[{"order_id": devis, "carrier_id": car}])
    odoo.call("choose.delivery.carrier", "update_price", ids=assistant)
    odoo.call("choose.delivery.carrier", "button_confirm", ids=assistant)
    odoo.call("sale.order", "action_confirm", ids=[devis])
