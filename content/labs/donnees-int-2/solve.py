"""Bonne correction de donnees-int-2 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""

CLIENT = ("x_nature", "=", "client")
CONTROLE = """
for fiche in records.filtered(lambda p: p.x_nature == 'client'):
    if not (fiche.phone and fiche.city and fiche.x_boutique_id):
        raise UserError("Fiche client incomplète : le téléphone, la ville et la boutique sont obligatoires.")
"""
DOUBLON = """
for fiche in records.filtered(lambda p: p.x_nature == 'client' and p.email):
    if env['res.partner'].search_count(
        [('x_nature', '=', 'client'), ('email', '=ilike', fiche.email), ('id', '!=', fiche.id)]
    ):
        raise UserError("Cette adresse e-mail appartient déjà à un autre client : ouvrez sa fiche.")
"""


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def mesurer(odoo):
    [directrice] = _ids(odoo, "res.partner", [("name", "=", "Rachelle Aké")])
    total = odoo.search_count("res.partner", [CLIENT])
    completes = odoo.search_count(
        "res.partner", [CLIENT, ("phone", "!=", False), ("city", "!=", False), ("x_boutique_id", "!=", False)]
    )
    fraiches = odoo.search_count("res.partner", [CLIENT, ("x_date_verification", ">=", "2026-01-01")])
    fiches = odoo.search_read("res.partner", [CLIENT], ["email", "phone", "country_id"])
    emails = len({f["email"] for f in fiches})
    codes = {r["id"]: r["code"] for r in odoo.search_read("res.country", [("code", "in", ["CI", "BF"])], ["code"])}
    contraires = sum(
        (f["phone"] or "").startswith({"CI": "+226", "BF": "+225"}[codes[f["country_id"][0]]]) for f in fiches
    )
    appeles = odoo.search_count("res.partner", [("category_id.name", "=", "Échantillon octobre 2026")])
    ecarts = odoo.search_count("res.partner", [("category_id.name", "=", "Écart constaté")])
    taux = {
        "Complétude": completes / total,
        "Unicité": emails / total,
        "Exactitude": 1 - ecarts / appeles,
        "Cohérence": 1 - contraires / total,
        "Fraîcheur": fraiches / total,
    }
    lignes = [f"{nom} : {100 * valeur:.1f} %".replace(".", ",") for nom, valeur in taux.items()]
    odoo.call(
        "res.partner",
        "message_post",
        ids=[directrice],
        body=" — ".join([*lignes, "Boutique la moins complète : B23"]),
        message_type="comment",
        subtype_xmlid="mail.mt_note",
    )


def corriger(odoo):
    regle = _ids(odoo, "data_merge.model", [("res_model_name", "=", "res.partner")])
    odoo.call("data_merge.model", "action_find_duplicates", ids=regle)
    for groupe in _ids(odoo, "data_merge.group", [("model_id", "in", regle)]):
        lignes = odoo.search_read("data_merge.record", [("group_id", "=", groupe)], ["res_id"])
        fiches = odoo.search_read("res.partner", [("id", "in", [x["res_id"] for x in lignes])], ["email", "ref"])
        if len(fiches) < 2 or len({f["email"] for f in fiches}) > 1:  # homonymes
            odoo.call("data_merge.group", "discard_records", ids=[groupe])
            continue
        [bonne] = [f["id"] for f in fiches if f["ref"]]
        principale = [x["id"] for x in lignes if x["res_id"] == bonne]
        odoo.call("data_merge.record", "write", ids=principale, vals={"is_master": True})
        odoo.call("data_merge.group", "merge_records", ids=[groupe])
    for boutique in odoo.search_read("res.partner", [("x_nature", "=", "boutique")], ["ref", "city"]):
        for champ, valeur in (("x_boutique_id", boutique["id"]), ("city", boutique["city"])):
            ids = _ids(odoo, "res.partner", [CLIENT, ("ref", "=like", f"{boutique['ref']}-%"), (champ, "=", False)])
            if ids:
                odoo.call("res.partner", "write", ids=ids, vals={champ: valeur})
    pays = {r["code"]: r["id"] for r in odoo.search_read("res.country", [("code", "in", ["CI", "BF"])], ["code"])}
    for indicatif, code in (("+226%", "BF"), ("+225%", "CI")):
        ids = _ids(odoo, "res.partner", [CLIENT, ("phone", "=like", indicatif), ("country_id", "!=", pays[code])])
        odoo.call("res.partner", "write", ids=ids, vals={"country_id": pays[code]})
    [etiquette] = _ids(odoo, "res.partner.category", [("name", "=", "À rappeler")])
    ids = _ids(odoo, "res.partner", [CLIENT, ("phone", "=", False)])
    odoo.call("res.partner", "write", ids=ids, vals={"category_id": [[4, etiquette]]})


def regle(odoo, nom, code, champs):
    [modele] = _ids(odoo, "ir.model", [("model", "=", "res.partner")])
    surveilles = _ids(odoo, "ir.model.fields", [("model", "=", "res.partner"), ("name", "in", champs)])
    action = {"name": nom, "model_id": modele, "state": "code", "usage": "base_automation", "code": code}
    odoo.call(
        "base.automation",
        "create",
        vals_list=[
            {
                "name": nom,
                "model_id": modele,
                "trigger": "on_create_or_write",
                "trigger_field_ids": [[6, 0, surveilles]],
                "action_server_ids": [[0, 0, action]],
            }
        ],
    )


def droits(odoo):
    [groupe] = odoo.search_read(
        "ir.model.data", [("module", "=", "base"), ("name", "=", "group_partner_manager")], ["res_id"]
    )
    equipe = _ids(odoo, "res.users", [("login", "=", "logistique")])
    odoo.call("res.users", "write", ids=equipe, vals={"group_ids": [[3, groupe["res_id"]]]})


def solve(odoo):
    mesurer(odoo)
    corriger(odoo)
    regle(odoo, "Clients : fiche complète", CONTROLE, ["phone", "city", "x_boutique_id", "x_nature"])
    regle(odoo, "Clients : e-mail unique", DOUBLON, ["email", "x_nature"])
    droits(odoo)
