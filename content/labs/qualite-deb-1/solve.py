"""Bonne correction de qualite-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def _article(odoo, code):
    return _ids(odoo, "product.product", [("default_code", "=", code)])


def _point(odoo, titre, operation, test, **valeurs):
    types = _ids(odoo, "stock.picking.type", [("code", "=", operation)])
    [test_id] = _ids(odoo, "quality.point.test_type", [("technical_name", "=", test)])
    vals = {"title": titre, "picking_type_ids": [[6, 0, types]], "test_type_id": test_id, **valeurs}
    return odoo.call("quality.point", "create", vals_list=[vals])


def _refuser(odoo, reception):
    """Même parcours que l'écran : bouton Contrôles qualité, Échec, puis confirmation de l'emplacement."""
    action = odoo.call("stock.picking", "check_quality", ids=reception)
    contexte = action["context"]
    assistant = odoo.call("quality.check.wizard", "create", vals_list=[{}], context=contexte)
    odoo.call("quality.check.wizard", "do_fail", ids=assistant, context=contexte)
    odoo.call("quality.check.wizard", "confirm_fail", ids=assistant, context=contexte)


def solve(odoo):
    quarantaine = _ids(odoo, "stock.location", [("name", "=", "Quarantaine")])
    _point(
        odoo,
        "Aspect des préformes",
        "incoming",
        "passfail",
        product_ids=[[6, 0, _article(odoo, "PREF-28")]],
        failure_location_ids=[[6, 0, quarantaine]],
    )
    _point(
        odoo,
        "Filetage des bouchons",
        "incoming",
        "passfail",
        product_ids=[[6, 0, _article(odoo, "BOU-28")]],
        measure_frequency_type="periodical",
        measure_frequency_unit_value=1,
        measure_frequency_unit="week",
    )
    bouteille = _article(odoo, "EAU-15")
    _point(
        odoo,
        "Volume de la bouteille",
        "mrp_operation",
        "measure",
        product_ids=[[6, 0, bouteille]],
        norm=1.5,
        norm_unit="L",
        tolerance_min=1.48,
        tolerance_max=1.52,
    )
    _point(odoo, "Palettes filmées et étiquetées", "outgoing", "passfail", measure_on="operation")

    ordre = odoo.call("mrp.production", "create", vals_list=[{"product_id": bouteille[0], "product_qty": 500}])
    odoo.call("mrp.production", "action_confirm", ids=ordre)
    odoo.call("mrp.production", "action_assign", ids=ordre)
    odoo.call("mrp.production", "write", ids=ordre, vals={"qty_producing": 500})
    for ligne in odoo.search_read(
        "stock.move", [("raw_material_production_id", "in", ordre)], ["id", "product_uom_qty"]
    ):
        odoo.call(
            "stock.move", "write", ids=[ligne["id"]], vals={"quantity": ligne["product_uom_qty"], "picked": True}
        )
    mesure = _ids(odoo, "quality.check", [("production_id", "in", ordre)])
    odoo.call("quality.check", "write", ids=mesure, vals={"measure": 1.51})
    odoo.call("quality.check", "do_measure", ids=mesure)
    odoo.call("mrp.production", "button_mark_done", ids=ordre)

    reception = _ids(odoo, "stock.picking", [("origin", "=", "AR-0412")])
    _refuser(odoo, reception)
    odoo.call("stock.picking", "button_validate", ids=reception)
    controle = _ids(odoo, "quality.check", [("picking_id", "in", reception), ("quality_state", "=", "fail")])
    odoo.call("quality.check", "do_alert", ids=controle)
    alerte = _ids(odoo, "quality.alert", [("check_id", "in", controle)])
    [yao] = _ids(odoo, "res.users", [("login", "=", "yao.brindou")])
    [cause] = _ids(odoo, "quality.reason", [("name", "in", ["Parts Quality", "Qualité des composants"])])
    odoo.call(
        "quality.alert",
        "write",
        ids=alerte,
        vals={
            "title": "Numéro de lot illisible, arrivage AR-0412",
            "user_id": yao,
            "reason_id": cause,
            "action_corrective": "<p>Le fournisseur reprend le lot et réimprime sous 5 jours.</p>",
        },
    )
