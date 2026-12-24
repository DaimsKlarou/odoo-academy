"""Bonne correction de fabrication-deb-3 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _un(odoo, model, domain, champ="id"):
    valeur = odoo.search_read(model, domain, [champ], order="id", limit=1)[0][champ]
    return valeur[0] if isinstance(valeur, list) else valeur


def _article(odoo, code):
    return _un(odoo, "product.product", [("default_code", "=", code)])


def regler(odoo):
    """Options, variantes, postes, nomenclatures et routes."""
    options = odoo.call(
        "res.config.settings",
        "create",
        vals_list=[{"group_product_variant": True, "group_mrp_routings": True, "replenish_on_order": True}],
    )
    odoo.call("res.config.settings", "execute", ids=options)

    bureau = _un(odoo, "product.product", [("default_code", "=", "BUR-DIR")], "product_tmpl_id")
    [attribut] = odoo.call(
        "product.attribute",
        "create",
        vals_list=[{"name": "Bois", "value_ids": [[0, 0, {"name": "Iroko"}], [0, 0, {"name": "Teck"}]]}],
    )
    valeurs = [r["id"] for r in odoo.search_read("product.attribute.value", [("attribute_id", "=", attribut)], ["id"])]
    ligne = {"attribute_id": attribut, "value_ids": [[6, 0, valeurs]]}
    odoo.call("product.template", "write", ids=[bureau], vals={"attribute_line_ids": [[0, 0, ligne]]})
    ptav = {
        r["name"]: r["id"]
        for r in odoo.search_read("product.template.attribute.value", [("product_tmpl_id", "=", bureau)], ["name"])
    }

    [scie] = odoo.call(
        "mrp.workcenter",
        "create",
        vals_list=[
            {
                "name": "Scie à panneaux",
                "costs_hour": 6000,
                "time_start": 30,
                "time_stop": 10,
                "capacity_ids": [[0, 0, {"capacity": 4, "time_start": 30, "time_stop": 10}]],
            }
        ],
    )
    [etabli] = odoo.call("mrp.workcenter", "create", vals_list=[{"name": "Établi de montage", "costs_hour": 3000}])

    def composant(code, quantite, *bois):
        ligne = {"product_id": _article(odoo, code), "product_qty": quantite}
        if bois:
            ligne["bom_product_template_attribute_value_ids"] = [[6, 0, [ptav[b] for b in bois]]]
        return [0, 0, ligne]

    caisson = _un(odoo, "product.product", [("default_code", "=", "CAI-3T")], "product_tmpl_id")
    decoupe = {"name": "Découpe", "workcenter_id": scie, "time_cycle_manual": 12}
    montage = {"name": "Assemblage", "workcenter_id": etabli, "time_cycle_manual": 45}
    odoo.call(
        "mrp.bom",
        "create",
        vals_list=[
            {
                "product_tmpl_id": caisson,
                "bom_line_ids": [composant("PAN-18", 2), composant("COU-45", 6), composant("VIS-40", 12)],
                "operation_ids": [[0, 0, decoupe]],
            },
            {
                "product_tmpl_id": bureau,
                "bom_line_ids": [
                    composant("CAI-3T", 1),
                    composant("PLA-IRO", 1, "Iroko"),
                    composant("PLA-TEC", 1, "Teck"),
                    composant("HUI-TEC", 1, "Teck"),
                    composant("PIE-ACI", 4),
                    composant("VIS-40", 8),
                ],
                "operation_ids": [[0, 0, montage]],
            },
        ],
    )
    route = _un(
        odoo, "ir.model.data", [("module", "=", "stock"), ("name", "=", "route_warehouse0_mto")], "res_id"
    )
    odoo.call("product.template", "write", ids=[bureau, caisson], vals={"route_ids": [[4, route]]})
    odoo.call("product.template", "write", ids=[caisson], vals={"tracking": "lot"})
    return bureau, ptav


def commander(odoo, bureau, ptav):
    teck = _un(
        odoo,
        "product.product",
        [("product_tmpl_id", "=", bureau), ("product_template_attribute_value_ids", "in", [ptav["Teck"]])],
    )
    commande = odoo.call(
        "sale.order",
        "create",
        vals_list=[
            {
                "partner_id": _un(odoo, "res.partner", [("name", "=", "Résidence Les Rôniers")]),
                "order_line": [[0, 0, {"product_id": teck, "product_uom_qty": 8, "price_unit": 285000}]],
            }
        ],
    )
    odoo.call("sale.order", "action_confirm", ids=commande)


def fabriquer_caissons(odoo, lot="PAN-B"):
    caisson = _article(odoo, "CAI-3T")
    ordre = _un(odoo, "mrp.production", [("product_id", "=", caisson)])
    [serie] = odoo.call("stock.lot", "create", vals_list=[{"name": "CAI-0912", "product_id": caisson}])
    odoo.call("mrp.production", "do_unreserve", ids=[ordre])
    odoo.call(
        "mrp.production", "write", ids=[ordre], vals={"lot_producing_ids": [[6, 0, [serie]]], "qty_producing": 8}
    )
    for mouvement in odoo.search_read(
        "stock.move", [("raw_material_production_id", "=", ordre)], ["product_id", "product_uom_qty", "product_uom"]
    ):
        ligne = {
            "product_id": mouvement["product_id"][0],
            "product_uom_id": mouvement["product_uom"][0],
            "quantity": mouvement["product_uom_qty"],
        }
        if "PAN-18" in mouvement["product_id"][1]:
            ligne["lot_id"] = _un(odoo, "stock.lot", [("name", "=", lot)])
        odoo.call("stock.move", "write", ids=[mouvement["id"]], vals={"move_line_ids": [[0, 0, ligne]], "picked": True})
    odoo.call("mrp.production", "button_mark_done", ids=[ordre])


def solve(odoo):
    bureau, ptav = regler(odoo)
    commander(odoo, bureau, ptav)
    fabriquer_caissons(odoo)
