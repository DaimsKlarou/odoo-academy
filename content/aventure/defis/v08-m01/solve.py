"""Bonne correction de v08-m01."""


def _xmlid(odoo, module, name):
    return odoo.search_read("ir.model.data", [("module", "=", module), ("name", "=", name)], ["res_id"], limit=1)[0]["res_id"]


def solve(odoo):
    # 1. Supprimer la règle large ajoutée pour la migration.
    rules = odoo.search_read("ir.rule", [("name", "=", "Achats : accès équipe (test de migration)")], ["id"])
    odoo.call("ir.rule", "unlink", ids=[r["id"] for r in rules])
    # 2. Rétablir le droit de création des vendeurs.
    odoo.call("ir.model.access", "write", ids=[_xmlid(odoo, "sale", "access_sale_order")], vals={"perm_create": True})
    # 3. Rétablir le domaine multi-société natif.
    odoo.call(
        "ir.rule",
        "write",
        ids=[_xmlid(odoo, "sale", "sale_order_comp_rule")],
        vals={"domain_force": "['|', ('company_id', '=', False), ('company_id', 'in', company_ids)]"},
    )
    # 4. Retirer le magasinier du groupe d'administration.
    user = odoo.search_read("res.users", [("login", "=", "i.coulibaly@treichville.test")], ["id"])[0]["id"]
    odoo.call("res.users", "write", ids=[user], vals={"group_ids": [(3, _xmlid(odoo, "base", "group_system"))]})
