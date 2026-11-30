"""Correcteur du lab siteweb-deb-1 (exécuté par l'API, hors du lab)."""

ARTICLES = ["PAG-KEN", "SAC-RAP", "COU-BRO"]


def site_renomme(ctx):
    sites = ctx.odoo.search_read("website", [], ["name"])
    if not any("kent" in s["name"].lower() and "atelier" in s["name"].lower() for s in sites):
        return False, "Le site s'appelle encore « My Website » : il doit s'appeler « Atelier Kenté »."
    return True, "Site renommé « Atelier Kenté »."


def contact_renseigne(ctx):
    company = ctx.odoo.search_read("res.company", [], ["email", "phone"], limit=1)[0]
    if "contact@atelier-kente.example.test" != (company["email"] or "").strip().lower():
        return False, "L'e-mail de la société doit être contact@atelier-kente.example.test."
    if not (company["phone"] or "").strip():
        return False, "Le téléphone de la société n'est pas renseigné."
    return True, "E-mail et téléphone de la société renseignés."


def page_et_menu(ctx):
    pages = ctx.odoo.search_read("website.page", [("url", "ilike", "propos")], ["url", "is_published", "name"])
    if not pages:
        return False, "Aucune page « À propos » n'existe."
    if not any(p["is_published"] for p in pages):
        return False, "La page « À propos » existe mais n'est pas publiée."
    menus = ctx.odoo.search_read("website.menu", [("url", "ilike", "propos")], ["name", "url"])
    if not menus:
        return False, "La page n'apparaît pas dans le menu du site."
    return True, "Page « À propos » publiée et présente dans le menu."


def articles_publies(ctx):
    products = ctx.odoo.search_read("product.template", [("default_code", "in", ARTICLES)], ["name", "is_published"])
    if len(products) < 3:
        return False, "Les trois articles doivent exister."
    missing = [p["name"] for p in products if not p["is_published"]]
    if missing:
        return False, f"Articles non publiés : {', '.join(missing)}."
    return True, "Les trois articles sont publiés sur la boutique."


def _invoice(ctx):
    inv = ctx.odoo.search_read(
        "account.move",
        [("partner_id.name", "=", "Awa Gnahoré"), ("move_type", "=", "out_invoice"), ("state", "=", "posted")],
        ["id", "amount_total", "payment_state"],
        limit=1,
    )
    return inv[0] if inv else None


def cliente_remboursee(ctx):
    invoice = _invoice(ctx)
    if not invoice:
        return False, "La facture de Mme Gnahoré a disparu."
    refunds = ctx.odoo.search_read(
        "account.move",
        [("move_type", "=", "out_refund"), ("state", "=", "posted"), ("reversed_entry_id", "=", invoice["id"])],
        ["amount_total"],
    )
    if not refunds or round(sum(r["amount_total"] for r in refunds)) != round(invoice["amount_total"]):
        return False, "Aucun avoir validé du montant total n'est rattaché à la facture."
    refund_ids = ctx.odoo.search_read(
        "account.move", [("move_type", "=", "out_refund"), ("reversed_entry_id", "=", invoice["id"])], ["payment_state"]
    )
    if any(r["payment_state"] not in ("paid", "in_payment") for r in refund_ids):
        return False, "L'avoir est validé mais le remboursement n'est pas enregistré (l'argent n'est pas rendu à la cliente)."
    return True, "Avoir validé et remboursement enregistré."


def garde_commande_conservee(ctx):
    orders = ctx.odoo.search_read("sale.order", [("partner_id.name", "=", "Awa Gnahoré")], ["state"])
    if not orders:
        return False, "La commande de Mme Gnahoré a été supprimée : la trace est perdue."
    return True, "Commande conservée."


CHECKS = [
    ("nom-site", "Site renommé « Atelier Kenté »", site_renomme),
    ("contact", "E-mail et téléphone de la société renseignés", contact_renseigne),
    ("page", "Page « À propos » publiée et dans le menu", page_et_menu),
    ("articles", "Trois articles publiés", articles_publies),
    ("remboursement", "Cliente remboursée par un avoir", cliente_remboursee),
    ("garde-commande", "Commande de Mme Gnahoré conservée", garde_commande_conservee),
]
