"""Bonne correction de modules-sur-mesure-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

Reproduit ce que ferait l'apprenant dans Réglages › Technique : modèle, champs, vues, action, menu et droits.
"""

MODEL = "x_demande_intervention"


def solve(odoo):
    model_id = odoo.call(
        "ir.model", "create", vals_list=[{"name": "Demande d'intervention", "model": MODEL, "state": "manual"}]
    )[0]
    odoo.call(
        "ir.model.fields",
        "create",
        vals_list=[
            {
                "name": "x_client_id",
                "model_id": model_id,
                "field_description": "Client",
                "ttype": "many2one",
                "relation": "res.partner",
                "state": "manual",
            },
            {
                "name": "x_priorite",
                "model_id": model_id,
                "field_description": "Priorité",
                "ttype": "selection",
                "state": "manual",
                "selection_ids": [
                    (0, 0, {"value": "basse", "name": "Basse", "sequence": 1}),
                    (0, 0, {"value": "normale", "name": "Normale", "sequence": 2}),
                    (0, 0, {"value": "urgente", "name": "Urgente", "sequence": 3}),
                ],
            },
            {
                "name": "x_description",
                "model_id": model_id,
                "field_description": "Description",
                "ttype": "text",
                "state": "manual",
            },
        ],
    )
    odoo.call(
        "ir.ui.view",
        "create",
        vals_list=[
            {
                "name": "x_demande_intervention.list",
                "model": MODEL,
                "type": "list",
                "arch": '<list><field name="x_name"/><field name="x_client_id"/><field name="x_priorite"/></list>',
            },
            {
                "name": "x_demande_intervention.form",
                "model": MODEL,
                "type": "form",
                "arch": (
                    "<form><sheet><group>"
                    '<field name="x_name"/><field name="x_client_id"/>'
                    '<field name="x_priorite"/><field name="x_description"/>'
                    "</group></sheet></form>"
                ),
            },
        ],
    )
    action = odoo.call(
        "ir.actions.act_window",
        "create",
        vals_list=[{"name": "Interventions", "res_model": MODEL, "view_mode": "list,form"}],
    )[0]
    odoo.call(
        "ir.ui.menu", "create", vals_list=[{"name": "Interventions", "action": f"ir.actions.act_window,{action}"}]
    )
    group = odoo.search_read("ir.model.data", [("module", "=", "base"), ("name", "=", "group_user")], ["res_id"])[0]
    odoo.call(
        "ir.model.access",
        "create",
        vals_list=[
            {
                "name": "x_demande_intervention : utilisateurs internes",
                "model_id": model_id,
                "group_id": group["res_id"],
                "perm_read": True,
                "perm_write": True,
                "perm_create": True,
                "perm_unlink": False,
            }
        ],
    )
