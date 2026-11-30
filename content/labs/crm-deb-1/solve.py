"""Solution crm-deb-1."""

CTX = {"active_test": False}


def _lead(odoo, name):
    return odoo.search_read("crm.lead", [("name", "ilike", name)], ["id"], context=CTX)[0]["id"]


def solve(odoo):
    # 1. Pistes : paramètre CRM.
    w = odoo.call("res.config.settings", "create", vals_list=[{"group_use_lead": True}])[0]
    odoo.call("res.config.settings", "execute", ids=[w])

    # 2. Étape Négociation avant Gagné.
    won = odoo.search_read("crm.stage", [("is_won", "=", True)], ["sequence"], limit=1)[0]
    odoo.call("crm.stage", "write", ids=[won["id"]], vals={"sequence": won["sequence"] + 2})
    odoo.call("crm.stage", "create", vals_list=[{"name": "Négociation", "sequence": won["sequence"]}])

    # 3. Conversion de la piste.
    kouassi = _lead(odoo, "Cabinet Kouassi")
    partner = odoo.search_read("res.partner", [("name", "=", "Cabinet Kouassi & Associés")], ["id"])
    pid = partner[0]["id"] if partner else odoo.call("res.partner", "create", vals_list=[
        {"name": "Cabinet Kouassi & Associés", "is_company": True}])[0]
    odoo.call("crm.lead", "write", ids=[kouassi], vals={"type": "opportunity", "partner_id": pid})

    # 4. Devis depuis l'opportunité.
    hotel = _lead(odoo, "Hôtel Lagune")
    lead = odoo.search_read("crm.lead", [("id", "=", hotel)], ["partner_id"])[0]
    odoo.call("sale.order", "create", vals_list=[{"partner_id": lead["partner_id"][0], "opportunity_id": hotel}])

    # 5. Opportunité perdue avec motif.
    reason = odoo.search_read("crm.lost.reason", [], ["id"], limit=1)[0]["id"]
    odoo.call("crm.lead", "action_set_lost", ids=[_lead(odoo, "Clinique Riviera")], lost_reason_id=reason)

    # 6. Réactivation.
    odoo.call("crm.lead", "action_unarchive", ids=[_lead(odoo, "Maquis de Yopougon")])
