"""Bonne correction de securite-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _xmlid(odoo, module, name):
    return odoo.search_read("ir.model.data", [("module", "=", module), ("name", "=", name)], ["res_id"], limit=1)[0]["res_id"]


def _user_id(odoo, login):
    return odoo.search_read("res.users", [("login", "=", login)], ["id"], limit=1)[0]["id"]


def solve(odoo):
    # 1. Archiver (et non supprimer) l'ancien commercial.
    odoo.call("res.users", "write", ids=[_user_id(odoo, "s.coulibaly")], vals={"active": False})
    # 2. Adama : remplacer « tous les documents » par « ses propres documents » (le menu déroulant « Ventes » de la fiche utilisateur).
    all_documents = _xmlid(odoo, "sales_team", "group_sale_salesman_all_leads")
    own_documents = _xmlid(odoo, "sales_team", "group_sale_salesman")
    odoo.call(
        "res.users",
        "write",
        ids=[_user_id(odoo, "a.bamba")],
        vals={"group_ids": [(3, all_documents), (4, own_documents)]},
    )
    # 3. Kader : retirer l'administration, garder les achats.
    odoo.call("res.users", "write", ids=[_user_id(odoo, "k.diallo")], vals={"group_ids": [(3, _xmlid(odoo, "base", "group_system"))]})
    # 4. Comptes clients sur invitation.
    param = odoo.search_read("ir.config_parameter", [("key", "=", "auth_signup.invitation_scope")], ["id"])[0]["id"]
    odoo.call("ir.config_parameter", "write", ids=[param], vals={"value": "b2b"})
