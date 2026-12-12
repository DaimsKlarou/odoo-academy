"""Correcteur du lab architecture-deb-1 (exécuté par l'API, hors du lab).

Lit l'état des actions planifiées (ir.cron) et des paramètres système (ir.config_parameter). Seul l'état final
compte, quelle que soit la façon de l'obtenir. La « garde- » protège l'action qui fonctionne.
"""

ALL = {"active_test": False}
ADRESSE = "https://erp.kouadio-transports.example"
MINUTES = {"minutes": 1, "hours": 60, "days": 1440, "weeks": 10080, "months": 43200}


def _cron(odoo, name):
    rows = odoo.search_read(
        "ir.cron", [("name", "=", name)], ["active", "interval_number", "interval_type"], context=ALL
    )
    return rows[0] if rows else None


def _param(odoo, key):
    rows = odoo.search_read("ir.config_parameter", [("key", "=", key)], ["value"])
    return rows[0]["value"] if rows else None


def relance_active(ctx):
    cron = _cron(ctx.odoo, "Relance des devis expirés")
    if not cron:
        return False, "L'action « Relance des devis expirés » a été supprimée : il fallait la réactiver."
    if not cron["active"]:
        return False, "L'action « Relance des devis expirés » est toujours désactivée."
    return True, "Les relances de devis expirés sont de nouveau planifiées."


def statistiques_espacees(ctx):
    cron = _cron(ctx.odoo, "Recalcul des statistiques de flotte")
    if not cron:
        return False, "L'action « Recalcul des statistiques de flotte » a été supprimée : il fallait l'espacer."
    if not cron["active"]:
        return False, "L'action « Recalcul des statistiques de flotte » est désactivée : le client veut un calcul par jour, pas aucun."
    minutes = cron["interval_number"] * MINUTES[cron["interval_type"]]
    if minutes < 1440:
        return False, "Le recalcul des statistiques est encore lancé plus d'une fois par jour."
    if minutes > 1440:
        return False, "Le recalcul des statistiques est lancé moins d'une fois par jour : le client veut exactement une exécution quotidienne."
    return True, "Le recalcul des statistiques ne tourne plus qu'une fois par jour."


def adresse_figee(ctx):
    url = (_param(ctx.odoo, "web.base.url") or "").rstrip("/")
    if url != ADRESSE:
        return False, f"web.base.url vaut « {url or 'rien'} » : l'adresse officielle du client est {ADRESSE}."
    gel = (_param(ctx.odoo, "web.base.url.freeze") or "").strip().lower()
    if gel in ("", "false", "0"):
        return False, "web.base.url est correct mais Odoo peut la réécrire à la connexion d'un administrateur : ajoutez web.base.url.freeze à True."
    return True, "L'adresse officielle est enregistrée et figée."


def facturation_intacte(ctx):
    cron = _cron(ctx.odoo, "Facturation des abonnements")
    if not cron:
        return False, "L'action « Facturation des abonnements » a été supprimée."
    if not cron["active"] or (cron["interval_number"], cron["interval_type"]) != (1, "days"):
        return False, "L'action « Facturation des abonnements » a été modifiée alors qu'elle fonctionnait."
    return True, "La facturation des abonnements est restée intacte."


CHECKS = [
    ("relance", "Relances des devis expirés réactivées", relance_active),
    ("frequence", "Statistiques de flotte : une fois par jour", statistiques_espacees),
    ("adresse", "Adresse du serveur correcte et figée", adresse_figee),
    ("garde-facturation", "Facturation des abonnements intacte", facturation_intacte),
]
