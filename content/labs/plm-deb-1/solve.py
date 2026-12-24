"""Bonne correction de plm-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _id(odoo, model, domain, **kwargs):
    return odoo.search_read(model, domain, ["id"], limit=1, **kwargs)[0]["id"]


def solve(odoo):
    def etape(**filtre):
        return _id(odoo, "mrp.eco.stage", [(k, "=", v) for k, v in filtre.items()], order="sequence, id")

    # La validation passe de la dernière étape à celle qui précède l'application (« En cours »).
    etapes = odoo.search_read("mrp.eco.stage", [], ["allow_apply_change"], order="sequence, id")
    en_cours = etapes[1]["id"]
    modele = _id(odoo, "mrp.eco.approval.template", [])
    odoo.call("mrp.eco.approval.template", "write", ids=[modele], vals={"stage_id": en_cours})

    produit = _id(odoo, "product.template", [("name", "=", "Bureau Lagune")])
    nomenclature = _id(odoo, "mrp.bom", [("product_tmpl_id", "=", produit)])
    type_modif = _id(odoo, "mrp.eco.type", [])
    [modification] = odoo.call(
        "mrp.eco",
        "create",
        vals_list=[
            {
                "name": "Pieds en métal",
                "type_id": type_modif,
                "stage_id": etapes[0]["id"],
                "type": "bom",
                "product_tmpl_id": produit,
                "bom_id": nomenclature,
            }
        ],
    )
    odoo.call("mrp.eco", "action_new_revision", ids=[modification])
    nouvelle = odoo.search_read("mrp.eco", [("id", "=", modification)], ["new_bom_id"])[0]["new_bom_id"][0]
    dans = [("bom_id", "=", nouvelle)]
    metal = _id(odoo, "product.product", [("name", "=", "Pied en métal")])
    pied = _id(odoo, "mrp.bom.line", [*dans, ("product_id.name", "=", "Pied en bois")])
    vis = _id(odoo, "mrp.bom.line", [*dans, ("product_id.name", "ilike", "Vis")])
    odoo.call("mrp.bom.line", "write", ids=[pied], vals={"product_id": metal})
    odoo.call("mrp.bom.line", "write", ids=[vis], vals={"product_qty": 20})
    montage = _id(odoo, "mrp.routing.workcenter", dans)
    odoo.call("mrp.routing.workcenter", "write", ids=[montage], vals={"time_cycle_manual": 40})
    plan = _id(odoo, "product.document", [("res_model", "=", "mrp.eco"), ("res_id", "=", modification)])
    odoo.call("product.document", "action_archive", ids=[plan])

    odoo.call("mrp.eco", "write", ids=[modification], vals={"stage_id": en_cours})
    odoo.call("mrp.eco", "approve", ids=[modification])
    odoo.call("mrp.eco", "write", ids=[modification], vals={"stage_id": etape(allow_apply_change=True)})
    odoo.call("mrp.eco", "action_apply", ids=[modification])

    bureau = _id(odoo, "product.product", [("name", "=", "Bureau Lagune")])
    ordre = odoo.call(
        "mrp.production",
        "create",
        vals_list=[{"product_id": bureau, "product_qty": 10, "origin": "Commande 2043"}],
    )
    odoo.call("mrp.production", "action_confirm", ids=ordre)
