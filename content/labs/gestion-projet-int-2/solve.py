"""Solution gestion-projet-int-2 : tout se paramètre, sans une ligne de code."""


def _xmlid(odoo, module, name):
    return odoo.search_read("ir.model.data", [("module", "=", module), ("name", "=", name)], ["res_id"])[0]["res_id"]


def _partner(odoo, name):
    return odoo.search_read("res.partner", [("name", "=", name)], ["id"])[0]["id"]


def solve(odoo):
    # 1. Limite de crédit (réglage de la Comptabilité, puis fiche du client) et listes de prix.
    settings = odoo.call("res.config.settings", "create", vals_list=[
        {"account_use_credit_limit": True, "group_product_pricelist": True}])[0]
    odoo.call("res.config.settings", "execute", ids=[settings])
    riviera = _partner(odoo, "Supermarché Riviera Plus")
    odoo.call("res.partner", "write", ids=[riviera], vals={"use_partner_credit_limit": True, "credit_limit": 2_000_000})

    # 2. Règle d'approbation (Studio) sur la confirmation des commandes remisées de plus de 10 %.
    sale_model = odoo.search_read("ir.model", [("model", "=", "sale.order")], ["id"])[0]["id"]
    odoo.call("studio.approval.rule", "create", vals_list=[{
        "name": "Remise de plus de 10 %", "model_id": sale_model, "method": "action_confirm",
        "domain": "[('order_line.discount', '>', 10)]",
        "approval_group_id": _xmlid(odoo, "sales_team", "group_sale_manager"),
    }])

    # 3. Fusion des deux fiches (assistant natif de fusion des contacts).
    keep = _partner(odoo, "Boutique Treichville Express")
    dup = _partner(odoo, "Boutique Treichville Express SARL")
    ctx = {"active_model": "res.partner", "active_ids": [keep, dup]}
    wizard = odoo.call("base.partner.merge.automatic.wizard", "create", vals_list=[
        {"partner_ids": [(6, 0, [keep, dup])], "dst_partner_id": keep}], context=ctx)[0]
    odoo.call("base.partner.merge.automatic.wizard", "action_merge", ids=[wizard], context=ctx)

    # 4. Étiquette « Dormant » sur les clients sans commande depuis plus de 90 jours.
    tag = odoo.call("res.partner.category", "create", vals_list=[{"name": "Dormant"}])[0]
    for name in ("Épicerie Cocody Angré", "Kiosque Marcory Zone 4", "Superette Port-Bouët"):
        odoo.call("res.partner", "write", ids=[_partner(odoo, name)], vals={"category_id": [(4, tag)]})

    # 5. Règle d'automatisation : à la confirmation, retirer l'étiquette du client (action « Mettre à jour »).
    state_sale = odoo.search_read(
        "ir.model.fields.selection",
        [("field_id.model", "=", "sale.order"), ("field_id.name", "=", "state"), ("value", "=", "sale")], ["id"])[0]["id"]
    odoo.call("base.automation", "create", vals_list=[{
        "name": "Client réactivé : retirer « Dormant »", "model_id": sale_model,
        "trigger": "on_state_set", "trg_selection_field_id": state_sale,
        "action_server_ids": [(0, 0, {
            "name": "Retirer l'étiquette Dormant du client", "model_id": sale_model, "state": "object_write",
            "update_path": "partner_id.category_id", "update_m2m_operation": "remove",
            "evaluation_type": "value", "resource_ref": f"res.partner.category,{tag}",
        })],
    }])

    # 6. Liste de prix des grossistes, attribuée sur leurs fiches.
    categ = odoo.search_read("product.category", [("name", "=", "Produits frais")], ["id"])[0]["id"]
    pricelist = odoo.call("product.pricelist", "create", vals_list=[{
        "name": "Grossistes",
        "item_ids": [(0, 0, {"applied_on": "2_product_category", "categ_id": categ,
                             "compute_price": "percentage", "percent_price": 8})],
    }])[0]
    for name in ("Grossiste Adjamé Roxy", "Grossiste Yopougon Siporex"):
        odoo.call("res.partner", "write", ids=[_partner(odoo, name)], vals={"property_product_pricelist": pricelist})

    # 7. Awa Touré : commerciale, ses propres documents seulement.
    awa = odoo.search_read("res.users", [("login", "=", "a.toure")], ["id"])[0]["id"]
    for xmlid in ("group_sale_manager", "group_sale_salesman_all_leads"):
        odoo.call("res.groups", "write", ids=[_xmlid(odoo, "sales_team", xmlid)], vals={"user_ids": [(3, awa)]})
    odoo.call("res.groups", "write", ids=[_xmlid(odoo, "sales_team", "group_sale_salesman")], vals={"user_ids": [(4, awa)]})
