"""Bonne correction de logistique-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""


def _transfert(odoo, tiers):
    [row] = odoo.search_read(
        "stock.picking", [("partner_id.name", "=", tiers), ("state", "not in", ["done", "cancel"])], ["id"]
    )
    return row["id"]


def _quantite(odoo, picking, quantite):
    [move] = odoo.search_read("stock.move", [("picking_id", "=", picking)], ["id"])
    odoo.call("stock.move", "write", ids=[move["id"]], vals={"quantity": quantite, "picked": True})


def _valider(odoo, picking):
    """Valide ; si Odoo demande quoi faire du reste, crée le reliquat."""
    action = odoo.call("stock.picking", "button_validate", ids=[picking])
    if isinstance(action, dict) and action.get("res_model") == "stock.backorder.confirmation":
        contexte = action["context"]
        assistant = odoo.call("stock.backorder.confirmation", "create", vals_list=[{}], context=contexte)
        odoo.call("stock.backorder.confirmation", "process", ids=assistant, context=contexte)


def _note(odoo, picking, texte):
    odoo.call("stock.picking", "message_post", ids=[picking], body=texte, message_type="comment")


def solve(odoo):
    poro = _transfert(odoo, "Grossiste du Poro")
    odoo.call("stock.picking", "write", ids=[poro], vals={"carrier_tracking_ref": "KHG-0812"})
    _valider(odoo, poro)

    cantine, clinique = _transfert(odoo, "Cantine du Banco"), _transfert(odoo, "Clinique des Cocotiers")
    odoo.call("stock.picking", "do_unreserve", ids=[cantine])
    odoo.call("stock.picking", "write", ids=[clinique], vals={"priority": "1"})
    odoo.call("stock.picking", "action_assign", ids=[clinique])
    _valider(odoo, clinique)

    lessive = _transfert(odoo, "Savonnerie du Sud")
    _quantite(odoo, lessive, 112)
    _note(odoo, lessive, "Bon de 120 cartons, 112 comptés deux fois avec le chauffeur. Manque 8.")
    _valider(odoo, lessive)

    balais = _transfert(odoo, "Lycée Les Palmiers")
    _quantite(odoo, balais, 18)
    _note(odoo, balais, "25 balais annoncés par Odoo, 18 trouvés en rayon. Rayon à recompter.")
    _valider(odoo, balais)
