"""Correcteur v09-m01 (exécuté par l'API, hors du lab). Commandes S00001 à S00004 ; la S00004 (6,5 M F) est confirmée."""

import ast
import re

NOGC = {"context": {"active_test": False}}


def _one(odoo, model, domain, fields):
    rows = odoo.search_read(model, domain, fields, limit=1, **NOGC)
    return rows[0] if rows else None


def _cron(odoo, name_part):
    return _one(odoo, "ir.cron", [("cron_name", "ilike", name_part)], ["active", "cron_name"])


def _automation(odoo, name):
    return _one(odoo, "base.automation", [("name", "=", name)], ["active", "filter_domain", "trigger"])


def _big_order(odoo):
    return _one(odoo, "sale.order", [("amount_total", ">", 5000000)], ["id", "state", "name"])


def vue_ok(ctx):
    arch = ctx.odoo.call("sale.order", "get_view", view_type="form")["arch"]
    tags = re.findall(r"<field\b[^>]*name=\"payment_term_id\"[^>]*>", arch)
    if not tags:
        return False, "Le champ « Conditions de paiement » n'apparaît plus du tout sur le formulaire de devis."
    if all(re.search(r"\binvisible=\"(1|True|true)\"", t) for t in tags):
        return False, "Le champ « Conditions de paiement » est masqué sur le formulaire de devis."
    return True, "Le champ « Conditions de paiement » est de nouveau visible."


def cron_relance(ctx):
    cron = _cron(ctx.odoo, "Relance quotidienne des factures")
    if not cron:
        return False, "La tâche planifiée de relance des factures échues a disparu."
    if not cron["active"]:
        return False, "La tâche planifiée de relance des factures échues est désactivée."
    return True, "La relance quotidienne des factures échues est active."


def alerte_importante(ctx):
    rule = _automation(ctx.odoo, "Alerte commande importante")
    if not rule:
        return False, "L'automatisation d'alerte pour les commandes importantes a disparu."
    if not rule["active"]:
        return False, "L'automatisation d'alerte est désactivée."
    order = _big_order(ctx.odoo)
    if not order or order["state"] not in ("sale", "done"):
        return False, "La commande de référence n'est plus confirmée."
    try:
        domain = ast.literal_eval(rule["filter_domain"] or "[]")
        matches = ctx.odoo.search_count("sale.order", [("id", "=", order["id"])] + domain)
    except Exception:
        return False, "Le filtre de l'automatisation est invalide."
    if not matches:
        return False, "Une commande confirmée de plus de cinq millions de francs ne déclenche pas l'alerte."
    return True, "Une commande confirmée importante déclenche bien l'alerte."


def modele_email(ctx):
    action = _one(
        ctx.odoo,
        "ir.actions.server",
        [("base_automation_id.name", "=", "Confirmation de commande : e-mail au client"), ("state", "=", "mail_post")],
        ["template_id"],
    )
    if not action or not action["template_id"]:
        return False, "L'automatisation de confirmation n'envoie plus d'e-mail de modèle."
    tpl = ctx.odoo.search_read("mail.template", [("id", "=", action["template_id"][0])], ["subject", "body_html"])[0]
    text = f"{tpl['subject'] or ''} {tpl['body_html'] or ''}".lower()
    if "signature" in text or "signer" in text or "confirm" not in text:
        return False, "Le client reçoit un e-mail qui ne correspond pas à une confirmation de commande."
    return True, "Le client reçoit bien un e-mail de confirmation de commande."


def sequence_ok(ctx):
    seq = _one(ctx.odoo, "ir.sequence", [("code", "=", "sale.order")], ["number_next_actual"])
    if not seq:
        return False, "La séquence des commandes de vente a disparu."
    numbers = [
        int(m.group(1))
        for o in ctx.odoo.search_read("sale.order", [], ["name"], **NOGC)
        if (m := re.search(r"(\d+)$", o["name"] or ""))
    ]
    if numbers and seq["number_next_actual"] <= max(numbers):
        return False, "La prochaine référence de commande existe déjà : le prochain devis sera un doublon."
    return True, "La numérotation des commandes repart au-delà de la dernière commande."


def garde_synchro(ctx):
    cron = _cron(ctx.odoo, "Synchronisation avec l'ancien logiciel")
    if not cron:
        return False, "La tâche de synchronisation de l'ancienne caisse a été supprimée."
    if cron["active"]:
        return False, "La synchronisation avec l'ancien logiciel de caisse a été réactivée alors qu'elle devait rester arrêtée."
    return True, "La synchronisation arrêtée volontairement est restée arrêtée."


def garde_automatismes(ctx):
    for name in ("Confirmation de commande : e-mail au client", "Alerte commande importante", "Nouveau contact : trace de création"):
        rule = _automation(ctx.odoo, name)
        if not rule or not rule["active"]:
            return False, "Une automatisation a été supprimée ou désactivée."
    templates = ctx.odoo.search_count("mail.template", [("name", "in", ["Confirmation de commande (client)", "Relance : devis en attente de signature"])])
    if templates < 2:
        return False, "Un modèle d'e-mail a été supprimé."
    if not _cron(ctx.odoo, "Rapport hebdomadaire des stocks") or not _cron(ctx.odoo, "Relance quotidienne"):
        return False, "Une tâche planifiée a été supprimée."
    if not _cron(ctx.odoo, "Rapport hebdomadaire des stocks")["active"]:
        return False, "Le rapport hebdomadaire des stocks a été désactivé."
    return True, "Aucun automatisme n'a été supprimé ni désactivé à tort."


def garde_commandes(ctx):
    orders = ctx.odoo.search_read("sale.order", [("name", "in", ["S00001", "S00002", "S00003", "S00004"])], ["state"])
    if len(orders) < 4 or not any(o["state"] in ("sale", "done") for o in orders):
        return False, "Des commandes ont été supprimées ou annulées."
    return True, "Les commandes existantes sont intactes."


CHECKS = [
    ("pb-vue", "Problème 1", vue_ok),
    ("pb-cron", "Problème 2", cron_relance),
    ("pb-alerte", "Problème 3", alerte_importante),
    ("pb-email", "Problème 4", modele_email),
    ("pb-sequence", "Problème 5", sequence_ok),
    ("garde-synchro", "Tâche arrêtée volontairement inchangée", garde_synchro),
    ("garde-automatismes", "Automatismes conservés", garde_automatismes),
    ("garde-commandes", "Commandes conservées", garde_commandes),
]
