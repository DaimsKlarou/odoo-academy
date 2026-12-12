"""Correcteur du lab securite-deb-1 (exécuté par l'API, hors du lab).

Les vérifications « garde- » protègent contre les corrections maladroites : elles doivent réussir avant ET après.
Les autres vérifient chacune un des quatre problèmes. Les accès sont contrôlés avec les droits réels de chaque
utilisateur (ctx.as_user), pas seulement en lisant ses groupes.
"""

from app.labs.odoo_client import OdooError

ALL = {"active_test": False}


def _xmlid(odoo, module, name):
    rows = odoo.search_read("ir.model.data", [("module", "=", module), ("name", "=", name)], ["res_id"], limit=1)
    return rows[0]["res_id"] if rows else None


def _user(odoo, login):
    rows = odoo.search_read("res.users", [("login", "=", login)], ["id", "active", "all_group_ids"], context=ALL, limit=1)
    return rows[0] if rows else None


def ancien_archive(ctx):
    seydou = _user(ctx.odoo, "s.coulibaly")
    if not seydou:
        return False, "Le compte de Seydou Coulibaly a été supprimé : il fallait l'archiver."
    if seydou["active"]:
        return False, "Le compte de Seydou Coulibaly est toujours actif : il peut encore se connecter."
    return True, "Compte archivé : plus de connexion possible."


def vendeur_isole(ctx):
    adama = _user(ctx.odoo, "a.bamba")
    autres = [("user_id", "!=", False), ("user_id", "!=", adama["id"])]
    if not ctx.odoo.search_count("sale.order", autres):
        return False, "Vérification impossible : les devis des collègues ont disparu."
    try:
        vus = ctx.as_user("a.bamba").search_count("sale.order", autres)
    except OdooError:
        return False, "Adama n'a plus accès aux devis du tout : il doit garder l'accès à ses propres devis."
    if vus:
        return False, f"Adama voit encore {vus} devis de ses collègues."
    return True, "Adama ne voit plus que ses propres devis."


def acheteur_sans_reglages(ctx):
    kader = _user(ctx.odoo, "k.diallo")
    if _xmlid(ctx.odoo, "base", "group_system") in kader["all_group_ids"]:
        return False, "Kader a toujours le droit « Administration : Réglages » : il peut modifier les utilisateurs."
    return True, "Kader n'est plus administrateur."


def inscription_sur_invitation(ctx):
    rows = ctx.odoo.search_read("ir.config_parameter", [("key", "=", "auth_signup.invitation_scope")], ["value"])
    value = rows[0]["value"] if rows else "b2b"  # sans paramètre, Odoo retombe sur « sur invitation »
    if value != "b2b":
        return False, "N'importe qui peut encore créer un compte depuis la page de connexion."
    return True, "Les comptes clients ne se créent plus que sur invitation."


def historique_conserve(ctx):
    seydou = _user(ctx.odoo, "s.coulibaly")
    if not seydou:
        return False, "Le compte de Seydou a été supprimé."
    ventes = ctx.odoo.search_count("sale.order", [("user_id", "=", seydou["id"])], context=ALL)
    if ventes < 2:
        return False, "L'historique de ventes de Seydou n'est plus rattaché à lui."
    return True, f"{ventes} devis de Seydou toujours rattachés à son nom."


def acces_necessaires(ctx):
    manques = []
    for login, model in (("m.kouame", "sale.order"), ("a.bamba", "sale.order"), ("k.diallo", "purchase.order")):
        if not ctx.as_user(login).call(model, "has_access", operation="write"):
            manques.append(f"{login} sur {model}")
    if manques:
        return False, "Accès nécessaires perdus : " + ", ".join(manques) + "."
    return True, "Mariam, Adama et Kader gardent leur accès de travail."


CHECKS = [
    ("archivage", "Compte de l'ancien commercial archivé", ancien_archive),
    ("isolement", "Adama ne voit que ses devis", vendeur_isole),
    ("reglages", "Kader n'a plus l'accès aux réglages", acheteur_sans_reglages),
    ("invitation", "Comptes clients sur invitation", inscription_sur_invitation),
    ("garde-historique", "Historique de ventes de Seydou conservé", historique_conserve),
    ("garde-acces", "Accès de travail conservés (Mariam, Adama, Kader)", acces_necessaires),
]
