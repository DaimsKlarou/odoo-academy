"""État initial crm-deb-1 : une piste, trois opportunités dont une déjà perdue (archivée)."""


def _id(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def seed(odoo):
    hotel = _id(odoo, "res.partner", [("name", "=", "Hôtel Lagune Plateau")])
    clinique = _id(odoo, "res.partner", [("name", "=", "Clinique Riviera")])
    maquis = _id(odoo, "res.partner", [("name", "=", "Restaurant Le Maquis de Yopougon")])
    fauteuil = _id(odoo, "product.product", [("default_code", "=", "FAU-ERG")])  # noqa: F841

    odoo.call(
        "crm.lead",
        "create",
        vals_list=[
            {
                "name": "Cabinet Kouassi - 10 fauteuils",
                "type": "lead",
                "contact_name": "Maître Yves Kouassi",
                "partner_name": "Cabinet Kouassi & Associés",
                "email_from": "contact@cabinet-kouassi.example",
                "description": "Rencontré au salon de Cocody. Qualifié par téléphone : besoin de 10 fauteuils.",
            },
            {"name": "Hôtel Lagune - ameublement chambres", "type": "opportunity", "partner_id": hotel,
             "expected_revenue": 4500000},
            {"name": "Clinique Riviera - armoires", "type": "opportunity", "partner_id": clinique,
             "expected_revenue": 1200000},
        ],
    )
    maquis_lead = odoo.call(
        "crm.lead",
        "create",
        vals_list=[
            {"name": "Maquis de Yopougon - mobilier terrasse", "type": "opportunity", "partner_id": maquis,
             "expected_revenue": 800000}
        ],
    )[0]
    reason = _id(odoo, "crm.lost.reason", [])
    odoo.call("crm.lead", "action_set_lost", ids=[maquis_lead], lost_reason_id=reason)
