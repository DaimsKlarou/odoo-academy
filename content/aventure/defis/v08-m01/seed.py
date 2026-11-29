"""Scénario v08-m01 : quatre désordres de droits (règle d'achat trop large, droit de création retiré,
règle multi-société détournée, magasinier administrateur) et trois fausses pistes (comptable, mot de passe, Paie)."""

PWD = "Academy-Test-2026!"


def _xmlid(odoo, module, name):
    return odoo.search_read("ir.model.data", [("module", "=", module), ("name", "=", name)], ["res_id"], limit=1)[0]["res_id"]


def _model(odoo, name):
    return odoo.search_read("ir.model", [("model", "=", name)], ["id"], limit=1)[0]["id"]


def _user(odoo, name, login, groups):
    ids = [_xmlid(odoo, *g.split(".", 1)) for g in groups]
    return odoo.call(
        "res.users",
        "create",
        vals_list=[{"name": name, "login": login, "password": PWD, "group_ids": [(6, 0, ids)]}],
    )[0]


def seed(odoo):
    base_user = "base.group_user"
    acheteur = _user(odoo, "Kader Sylla", "k.sylla@treichville.test", [base_user, "purchase.group_purchase_user"])
    _user(odoo, "Rokia Diabaté", "r.diabate@treichville.test", [base_user, "sales_team.group_sale_salesman"])
    _user(odoo, "Aminata Fofana", "a.fofana@treichville.test", [base_user, "account.group_account_invoice"])
    _user(odoo, "Ismaël Coulibaly", "i.coulibaly@treichville.test", [base_user, "stock.group_stock_user", "base.group_system"])
    _user(odoo, "Yao Brou (stagiaire)", "stagiaire@treichville.test", [base_user])

    # Filiale logistique (deuxième société).
    ci = _xmlid(odoo, "base", "ci")
    odoo.call("res.company", "create", vals_list=[{"name": "Vridi Logistique SARL", "country_id": ci, "city": "Abidjan"}])

    # 1. Achats : règle personnelle des acheteurs (saine) + règle large ajoutée « pour la migration ».
    purchase_model = _model(odoo, "purchase.order")
    odoo.call(
        "ir.rule",
        "create",
        vals_list=[
            {
                "name": "Achats : chaque acheteur voit ses commandes",
                "model_id": purchase_model,
                "domain_force": "[('user_id', '=', user.id)]",
                "groups": [(6, 0, [_xmlid(odoo, "purchase", "group_purchase_user")])],
            },
            {
                "name": "Achats : accès équipe (test de migration)",
                "model_id": purchase_model,
                "domain_force": "[(1, '=', 1)]",
                "groups": [(6, 0, [_xmlid(odoo, "base", "group_user")])],
            },
        ],
    )
    # Quelques commandes pour que le désordre soit visible.
    vendor = odoo.call("res.partner", "create", vals_list=[{"name": "Cimenterie de Vridi (achats)", "supplier_rank": 1}])[0]
    product = odoo.search_read("product.product", [("default_code", "=", "CIM-50")], ["id"], limit=1)[0]["id"]
    odoo.call(
        "purchase.order",
        "create",
        vals_list=[
            {"partner_id": vendor, "user_id": acheteur, "order_line": [(0, 0, {"product_id": product, "product_qty": 10, "price_unit": 4800})]},
            {"partner_id": vendor, "user_id": 2, "order_line": [(0, 0, {"product_id": product, "product_qty": 40, "price_unit": 4700})]},
        ],
    )

    # 2. Ventes : le droit de création des vendeurs sur les commandes de vente a été retiré.
    odoo.call("ir.model.access", "write", ids=[_xmlid(odoo, "sale", "access_sale_order")], vals={"perm_create": False})

    # 3. Multi-société : la règle native est remplacée par un domaine qui laisse tout passer.
    odoo.call("ir.rule", "write", ids=[_xmlid(odoo, "sale", "sale_order_comp_rule")], vals={"domain_force": "[(1, '=', 1)]"})
