"""Bonne correction de donnees-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def solve(odoo):
    [article] = odoo.search_read("product.product", [("default_code", "=", "CLI-045")], ["product_tmpl_id"])
    fiche = article["product_tmpl_id"][0]
    odoo.call(
        "product.template",
        "message_post",
        ids=[fiche],
        body=(
            "Marge de novembre 2026 : 12 % dans Odoo, 9 % en comptabilité. Le coût de cette fiche est de 1 800 FCFA. "
            "La facture ISD-7743 donne 18 000 FCFA. Écart : 16 200 x 100 ventilateurs vendus = 1 620 000 FCFA."
        ),
        message_type="comment",
        subtype_xmlid="mail.mt_note",
    )
    [acheteuse] = odoo.search_read("res.users", [("login", "=", "nadege.kipre")], ["id"])
    odoo.call(
        "product.template",
        "activity_schedule",
        ids=[fiche],
        act_type_xmlid="mail.mail_activity_data_todo",
        summary="Vérifier le coût de l'article",
        user_id=acheteuse["id"],
        date_deadline="2026-12-31",
    )
