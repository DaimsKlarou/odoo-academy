"""Correcteur du lab contacts-deb-1 (exécuté par l'API, hors du lab)."""

ALL = {"active_test": False}


def _companies(ctx, name_filter, fields, active_only=True):
    domain = [("is_company", "=", True), ("name", "ilike", name_filter)]
    if active_only:
        domain.append(("active", "=", True))
    return ctx.odoo.search_read("res.partner", domain, fields, context=ALL)


def doublon_fusionne(ctx):
    fiches = _companies(ctx, "lagune", ["name", "phone", "email"])
    if len(fiches) != 1:
        return False, f"{len(fiches)} fiches actives « Lagune Matériaux » au lieu d'une seule."
    fiche = fiches[0]
    if not fiche["phone"] or not fiche["email"]:
        return False, "La fiche restante a perdu le téléphone ou l'e-mail : les informations des deux fiches doivent être conservées."
    return True, "Une seule fiche, qui garde le téléphone et l'e-mail."


def contact_rattache(ctx):
    contacts = ctx.odoo.search_read(
        "res.partner", [("name", "ilike", "ibrahim kon")], ["parent_id", "function"], context=ALL
    )
    if not contacts:
        return False, "La fiche d'Ibrahim Koné est introuvable."
    contact = contacts[0]
    parent = contact["parent_id"]
    if not parent or "kon" not in str(parent).lower():
        return False, "Ibrahim Koné n'est pas rattaché à la société Koné & Fils."
    if not contact["function"] or "achat" not in contact["function"].lower():
        return False, "Sa fonction (responsable achats) n'est pas renseignée."
    return True, "Rattaché à Koné & Fils, fonction renseignée."


def adresse_livraison(ctx):
    societes = _companies(ctx, "kon", ["id"])
    if not societes:
        return False, "La société Koné & Fils est introuvable."
    livraisons = ctx.odoo.search_read(
        "res.partner",
        [("parent_id", "=", societes[0]["id"]), ("type", "=", "delivery")],
        ["name", "street", "street2", "city"],
    )
    vridi = [a for a in livraisons if "vridi" in " ".join(str(a[f] or "") for f in ("name", "street", "street2")).lower()]
    if not vridi:
        return False, "Aucune adresse de type « Livraison » mentionnant Vridi sous Koné & Fils."
    return True, "Adresse de livraison de Vridi créée."


def etiquette_grossiste(ctx):
    tagged = ctx.odoo.search_read(
        "res.partner",
        [("category_id.name", "ilike", "grossiste"), ("active", "=", True)],
        ["name"],
    )
    names = " ".join(p["name"].lower() for p in tagged)
    missing = [label for key, label in (("kon", "Koné & Fils"), ("lagune", "Lagune Matériaux")) if key not in names]
    if missing:
        return False, f"L'étiquette « Client grossiste » manque sur : {', '.join(missing)}."
    return True, "Étiquette appliquée aux deux clients grossistes."


def fournisseur_archive(ctx):
    fiches = _companies(ctx, "ancien fournisseur", ["active"], active_only=False)
    if not fiches:
        return False, "La fiche a été supprimée : son historique est perdu. Il fallait l'archiver."
    if any(f["active"] for f in fiches):
        return False, "L'ancien fournisseur est toujours actif dans la liste."
    return True, "Archivé : il n'apparaît plus, mais son historique est conservé."


CHECKS = [
    ("doublon", "Doublon de Lagune Matériaux fusionné", doublon_fusionne),
    ("rattachement", "Ibrahim Koné rattaché à Koné & Fils", contact_rattache),
    ("livraison", "Adresse de livraison de Vridi", adresse_livraison),
    ("etiquette", "Étiquette « Client grossiste »", etiquette_grossiste),
    ("archivage", "Ancien fournisseur archivé, pas supprimé", fournisseur_archive),
]
