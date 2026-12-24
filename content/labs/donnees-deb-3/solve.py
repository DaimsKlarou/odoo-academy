"""Bonne correction de donnees-deb-3 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""

FAMILLES = {"PLO": "Plomberie", "ELE": "Électricité", "PEI": "Peinture", "OUT": "Outillage", "VIS": "Visserie"}


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def solve(odoo):
    # Déduplication : la règle livrée ne regarde que les personnes, on l'étend aux sociétés.
    regle = _ids(odoo, "data_merge.model", [("res_model_name", "=", "res.partner")])
    odoo.call("data_merge.model", "write", ids=regle, vals={"domain": "[('customer_rank', '>', 0)]"})
    odoo.call("data_merge.model", "action_find_duplicates", ids=regle)
    for groupe in _ids(odoo, "data_merge.group", [("model_id", "in", regle)]):
        lignes = odoo.search_read("data_merge.record", [("group_id", "=", groupe)], ["res_id"])
        fiches = odoo.search_read("res.partner", [("id", "in", [x["res_id"] for x in lignes])], ["email", "ref"])
        if len({f["email"] for f in fiches}) > 1:  # homonymes
            odoo.call("data_merge.group", "discard_records", ids=[groupe])
            continue
        [bonne] = [f["id"] for f in fiches if f["ref"]]
        principale = [x["id"] for x in lignes if x["res_id"] == bonne]
        odoo.call("data_merge.record", "write", ids=principale, vals={"is_master": True})
        odoo.call("data_merge.group", "merge_records", ids=[groupe])

    # Nettoyage des champs : la règle « Contact » propose les espaces en trop et le format des téléphones.
    regle = _ids(odoo, "data_cleaning.model", [("res_model_name", "=", "res.partner")])
    odoo.call("data_cleaning.model", "action_clean_records", ids=regle)
    odoo.call("data_cleaning.record", "action_validate", ids=_ids(odoo, "data_cleaning.record", []))

    for code, famille in FAMILLES.items():
        [categorie] = _ids(odoo, "product.category", [("name", "=", famille)])
        articles = _ids(odoo, "product.template", [("default_code", "=like", f"{code}-%"), ("categ_id", "=", False)])
        odoo.call("product.template", "write", ids=articles, vals={"categ_id": categorie})
