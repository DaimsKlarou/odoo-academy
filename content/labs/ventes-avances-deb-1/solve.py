"""Bonne correction de ventes-avances-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _id(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], order="id")[0]["id"]


def solve(odoo):
    caisse = _id(odoo, "account.journal", [("code", "=", "CSH1")])
    brou = _id(odoo, "res.partner", [("name", "=", "Kouamé Brou")])
    payment = odoo.call(
        "account.payment",
        "create",
        vals_list=[
            {
                "payment_type": "inbound",
                "partner_type": "customer",
                "partner_id": brou,
                "amount": 350000,
                "journal_id": caisse,
                "memo": "Avance groupe électrogène, reçu 214",
            }
        ],
    )
    odoo.call("account.payment", "action_post", ids=payment)

    errone = _id(odoo, "account.payment", [("memo", "ilike", "209")])
    anyama = _id(odoo, "res.partner", [("name", "=", "Traoré Moussa"), ("street", "ilike", "anyama")])
    odoo.call("account.payment", "action_draft", ids=[errone])
    odoo.call("account.payment", "write", ids=[errone], vals={"partner_id": anyama})
    odoo.call("account.payment", "action_post", ids=[errone])

    doublon = _id(odoo, "account.payment", [("memo", "ilike", "211")])
    odoo.call("account.payment", "action_draft", ids=[doublon])
    odoo.call("account.payment", "action_cancel", ids=[doublon])

    aka = _id(odoo, "res.partner", [("name", "=", "Solange Aka")])
    # Comme le bouton « Note » du fil de discussion.
    odoo.call(
        "res.partner",
        "message_post",
        ids=[aka],
        body="Avance disponible : 287 000 FCFA",
        message_type="comment",
        subtype_xmlid="mail.mt_note",
    )
