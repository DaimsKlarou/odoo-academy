"""Solution pos-deb-1 : paramétrage du kiosque, puis essai de caisse complet jusqu'à la clôture.

La vente et le remboursement passent par la même méthode que l'écran de caisse (`pos.order.sync_from_ui`).
"""

import uuid
from datetime import UTC, datetime


def _xmlid(odoo, module, name):
    return odoo.search_read("ir.model.data", [("module", "=", module), ("name", "=", name)], ["res_id"])[0]["res_id"]


def _product(odoo, code):
    return odoo.search_read("product.product", [("default_code", "=", code)], ["id", "list_price", "taxes_id"])[0]


def _amounts(odoo, product, qty):
    """Montants hors taxes et TTC d'une ligne, calculés par Odoo avec les taxes de l'article."""
    if not product["taxes_id"]:
        total = product["list_price"] * qty
        return total, total
    res = odoo.call("account.tax", "compute_all", ids=product["taxes_id"], price_unit=product["list_price"], quantity=qty)
    return res["total_excluded"], res["total_included"]


def _line(odoo, product, qty, **extra):
    excl, incl = _amounts(odoo, product, qty)
    return (0, 0, {
        "product_id": product["id"],
        "qty": qty,
        "price_unit": product["list_price"],
        "discount": 0,
        "tax_ids": [(6, 0, product["taxes_id"])],
        "price_subtotal": excl,
        "price_subtotal_incl": incl,
        "pack_lot_ids": [],
        "price_type": "automatic",
        **extra,
    })


def _order(session, lines, payments, **extra):
    order_uuid = str(uuid.uuid4())
    total = sum(line[2]["price_subtotal_incl"] for line in lines)
    base = sum(line[2]["price_subtotal"] for line in lines)
    return order_uuid, {
        "uuid": order_uuid,
        "name": f"Order {order_uuid}",
        "session_id": session,
        "state": "paid",
        "date_order": datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S"),
        "lines": lines,
        "payment_ids": [(0, 0, {"amount": total if amount is None else amount, "payment_method_id": method})
                        for method, amount in payments],
        "amount_total": total,
        "amount_tax": total - base,
        "amount_paid": total,
        "amount_return": 0,
        "to_invoice": False,
        "last_order_preparation_change": "{}",
        **extra,
    }


def solve(odoo):
    company = odoo.search_read("res.company", [], ["id"], limit=1)[0]["id"]

    def journal(name, code, kind):
        return odoo.call("account.journal", "create", vals_list=[
            {"name": name, "code": code, "type": kind, "company_id": company}])[0]

    # 1. Espèces propres au kiosque, Mobile Money sur un journal de banque, puis la caisse elle-même.
    cash = odoo.call("pos.payment.method", "create", vals_list=[
        {"name": "Espèces Kiosque", "journal_id": journal("Caisse Kiosque Treichville", "CKT", "cash")}])[0]
    momo = odoo.call("pos.payment.method", "create", vals_list=[
        {"name": "Mobile Money", "journal_id": journal("Mobile Money", "MOMO", "bank")}])[0]
    kiosque = odoo.call("pos.config", "create", vals_list=[
        {"name": "Kiosque Treichville", "payment_method_ids": [(6, 0, [cash, momo])]}])[0]

    # 2. L'huile devient vendable en caisse, à son nouveau prix.
    huile_id = _product(odoo, "HUI-1")["id"]
    odoo.call("product.product", "write", ids=[huile_id], vals={"available_in_pos": True, "list_price": 1800})

    # 3. Koffi encaisse, sans administrer.
    koffi = odoo.search_read("res.users", [("login", "=", "caissier.treichville")], ["id"])[0]["id"]
    odoo.call("res.groups", "write", ids=[_xmlid(odoo, "point_of_sale", "group_pos_user")], vals={"user_ids": [(4, koffi)]})

    # 4. Ouverture avec un fond de caisse de 10 000 FCFA.
    odoo.call("pos.config", "open_ui", ids=[kiosque])
    session = odoo.search_read("pos.config", [("id", "=", kiosque)], ["current_session_id"])[0]["current_session_id"][0]
    odoo.call("pos.session", "set_opening_control", ids=[session], cashbox_value=10000, notes="")

    # 5. Vente payée par Mobile Money.
    riz, huile = _product(odoo, "RIZ-5"), _product(odoo, "HUI-1")
    sale_uuid, sale = _order(session, [_line(odoo, riz, 2), _line(odoo, huile, 3)], [(momo, None)])
    odoo.call("pos.order", "sync_from_ui", orders=[sale])

    # 6. Remboursement d'une bouteille, rattaché à la ligne d'origine, rendu en espèces.
    origin = odoo.search_read(
        "pos.order.line", [("order_id.uuid", "=", sale_uuid), ("product_id", "=", huile["id"])], ["id"])[0]["id"]
    _refund_uuid, refund = _order(
        session, [_line(odoo, huile, -1, refunded_orderline_id=origin)], [(cash, None)], is_refund=True)
    odoo.call("pos.order", "sync_from_ui", orders=[refund])

    # 7. Clôture : les espèces comptées = fond de caisse − remboursement.
    counted = 10000 + refund["amount_total"]
    odoo.call("pos.session", "post_closing_cash_details", ids=[session], counted_cash=counted)
    result = odoo.call("pos.session", "close_session_from_ui", ids=[session])
    if not result.get("successful"):
        raise RuntimeError(f"Clôture refusée : {result}")
