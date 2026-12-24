"""Bonne correction de ventes-avances-int-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def _ouvertes(odoo, client):
    return [
        ("partner_id.name", "=", client),
        ("parent_state", "=", "posted"),
        ("account_id.account_type", "=", "asset_receivable"),
        ("reconciled", "=", False),
    ]


def solve(odoo):
    lignes = _ids(odoo, "account.move.line", _ouvertes(odoo, "Poissonnerie du Port"))
    odoo.call("account.move.line", "reconcile", ids=lignes)

    [chambre] = odoo.search_read(
        "account.move.line", [("name", "=", "Chambre froide n° 2"), ("display_type", "=", "product")], ["move_id"]
    )
    clinique = _ouvertes(odoo, "Clinique du Lac")
    lignes = _ids(odoo, "account.move.line", [*clinique, ("payment_id", "!=", False)])
    lignes += _ids(odoo, "account.move.line", [*clinique, ("move_id", "=", chambre["move_id"][0])])
    odoo.call("account.move.line", "reconcile", ids=lignes)

    [creance] = _ids(odoo, "account.account", [("code", "=", "411100")])
    [avances] = _ids(odoo, "account.account", [("code", "=", "419100")])
    journal = _ids(odoo, "account.journal", [("type", "=", "general")])[0]
    lignes = []
    for client, montant in (("Maquis Chez Tantie", 400000), ("Boucherie Centrale", 250000)):
        [partner] = _ids(odoo, "res.partner", [("name", "=", client)])
        lignes.append([0, 0, {"account_id": creance, "partner_id": partner, "debit": montant}])
        lignes.append([0, 0, {"account_id": avances, "partner_id": partner, "credit": montant}])
    ecriture = odoo.call(
        "account.move",
        "create",
        vals_list=[
            {
                "move_type": "entry",
                "journal_id": journal,
                "date": "2026-12-31",
                "ref": "Reclassement des avances clients au 31/12",
                "line_ids": lignes,
            }
        ],
    )
    odoo.call("account.move", "action_post", ids=ecriture)
    contexte = {"active_model": "account.move", "active_ids": ecriture}
    assistant = odoo.call(
        "account.move.reversal",
        "create",
        vals_list=[{"journal_id": journal, "date": "2027-01-01"}],
        context=contexte,
    )
    odoo.call("account.move.reversal", "refund_moves", ids=assistant, context=contexte)
