# Base saine du profil « assurance », exécutée une fois dans `odoo shell` (Odoo 19). Toutes les données sont fictives.
# Odoo n'a pas d'application d'assurance : ce script en crée une petite, avec des modèles et des champs « x_ » comme
# le ferait un intégrateur sans code. Elle contient des clients et un vocabulaire, aucun contrat : chaque lab injecte
# les siens par l'API (seed.py). Les règles des produits sont des réglages fictifs, pas des règles de droit.
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Assurances de la Lagune",
        "street": "Avenue Chardy",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 20 00 00 20",
    }
)
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

SELECTIONS = {
    ("x_produit", "x_branche"): [
        ("auto", "Automobile"),
        ("sante", "Santé"),
        ("habitation", "Habitation"),
        ("vie", "Vie"),
    ],
    ("x_police", "x_etat"): [
        ("projet", "Proposition"),
        ("vigueur", "En vigueur"),
        ("suspendue", "Suspendue"),
        ("resiliee", "Résiliée"),
    ],
    ("x_sinistre", "x_etat"): [
        ("declare", "Déclaré"),
        ("instruction", "En instruction"),
        ("accepte", "Accepté"),
        ("regle", "Réglé"),
        ("rejete", "Rejeté"),
        ("clos", "Clos"),
    ],
}
# modèle : (libellé, suivi des messages, [(champ, libellé, type, modèle lié, obligatoire)])
MODELES = {
    "x_produit": (
        "Produit d'assurance",
        False,
        [
            ("x_name", "Nom", "char", None, True),
            ("x_branche", "Branche", "selection", None, True),
            ("x_article_id", "Article facturé", "many2one", "product.product", False),
            ("x_conditions", "Conditions", "text", None, False),
        ],
    ),
    "x_garantie": (
        "Garantie",
        False,
        [
            ("x_name", "Garantie", "char", None, True),
            ("x_produit_id", "Produit", "many2one", "x_produit", True),
            ("x_taux", "Taux pris en charge (%)", "float", None, False),
            ("x_franchise", "Franchise", "float", None, False),
            ("x_plafond", "Plafond (0 = aucun)", "float", None, False),
            ("x_carence_jours", "Délai de carence (jours)", "integer", None, False),
        ],
    ),
    "x_police": (
        "Police",
        True,
        [
            ("x_name", "Numéro de police", "char", None, True),
            ("x_produit_id", "Produit", "many2one", "x_produit", True),
            ("x_souscripteur_id", "Souscripteur", "many2one", "res.partner", True),
            ("x_assure_ids", "Assurés", "many2many", "res.partner", False),
            ("x_beneficiaire_ids", "Bénéficiaires", "many2many", "res.partner", False),
            ("x_courtier_id", "Courtier", "many2one", "res.partner", False),
            ("x_date_effet", "Date d'effet", "date", None, False),
            ("x_date_echeance", "Échéance", "date", None, False),
            ("x_date_resiliation", "Date de résiliation", "date", None, False),
            ("x_motif_resiliation", "Motif de résiliation", "char", None, False),
            ("x_etat", "État", "selection", None, True),
            ("x_capital", "Capital ou valeur assurée", "float", None, False),
            ("x_prime_annuelle", "Prime annuelle", "float", None, False),
            ("x_abonnement_id", "Abonnement", "many2one", "sale.order", False),
        ],
    ),
    "x_sinistre": (
        "Sinistre",
        True,
        [
            ("x_name", "Numéro de sinistre", "char", None, True),
            ("x_police_id", "Police", "many2one", "x_police", True),
            ("x_garantie_id", "Garantie", "many2one", "x_garantie", False),
            ("x_assure_id", "Assuré concerné", "many2one", "res.partner", False),
            ("x_date_survenance", "Date de survenance", "date", None, False),
            ("x_date_declaration", "Date de déclaration", "date", None, False),
            ("x_circonstances", "Circonstances", "text", None, False),
            ("x_pieces", "Pièces reçues", "text", None, False),
            ("x_date_complet", "Dossier complet le", "date", None, False),
            ("x_montant_dommage", "Montant du dommage", "float", None, False),
            ("x_valeur_reelle", "Valeur réelle du bien", "float", None, False),
            ("x_autre_prise_en_charge", "Déjà pris en charge par ailleurs", "float", None, False),
            ("x_provision", "Provision", "float", None, False),
            ("x_indemnite", "Indemnité", "float", None, False),
            ("x_date_reglement", "Date de règlement", "date", None, False),
            ("x_etat", "État", "selection", None, True),
            ("x_motif_rejet", "Motif du rejet", "text", None, False),
        ],
    ),
}

Model = env["ir.model"]  # noqa: F821
Field = env["ir.model.fields"]  # noqa: F821
for technique, (libelle, suivi, _champs) in MODELES.items():
    # Un modèle manuel reçoit lui-même son champ x_name.
    Model.create({"name": libelle, "model": technique, "state": "manual", "is_mail_thread": suivi})
for technique, (_libelle, _suivi, champs) in MODELES.items():
    modele = Model._get(technique)
    for champ, etiquette, ttype, lie, requis in champs:
        existant = Field._get(technique, champ)
        if existant:
            existant.write({"field_description": etiquette, "required": requis})
            continue
        valeurs = {
            "model_id": modele.id,
            "name": champ,
            "field_description": etiquette,
            "ttype": ttype,
            "required": requis and ttype != "many2one",
            "state": "manual",
        }
        if lie:
            valeurs["relation"] = lie
        if ttype == "many2one":
            valeurs["on_delete"] = "restrict"
            valeurs["required"] = requis
        if ttype == "many2many":
            # Une table par champ : par défaut, deux champs vers le même modèle partageraient la même.
            valeurs["relation_table"] = f"{technique}_{champ.removeprefix('x_')}_rel"
        if ttype == "selection":
            valeurs["selection_ids"] = [
                (0, 0, {"value": code, "name": nom, "sequence": rang})
                for rang, (code, nom) in enumerate(SELECTIONS[technique, champ])
            ]
        Field.create(valeurs)
    env["ir.model.access"].create(  # noqa: F821
        {
            "name": f"{technique} : utilisateurs",
            "model_id": modele.id,
            "group_id": env.ref("base.group_user").id,  # noqa: F821
            **dict.fromkeys(("perm_read", "perm_write", "perm_create", "perm_unlink"), True),
        }
    )
for technique, champ, relation in (
    ("x_produit", "x_garantie_ids", ("x_garantie", "x_produit_id", "Garanties")),
    ("x_police", "x_sinistre_ids", ("x_sinistre", "x_police_id", "Sinistres")),
):
    Field.create(
        {
            "model_id": Model._get(technique).id,
            "name": champ,
            "field_description": relation[2],
            "ttype": "one2many",
            "relation": relation[0],
            "relation_field": relation[1],
            "state": "manual",
        }
    )
for technique, defaut in (("x_police", "projet"), ("x_sinistre", "declare")):
    env["ir.default"].set(technique, "x_etat", defaut)  # noqa: F821

LISTES = {
    "x_produit": ["x_name", "x_branche", "x_article_id"],
    "x_garantie": ["x_produit_id", "x_name", "x_taux", "x_franchise", "x_plafond", "x_carence_jours"],
    "x_police": [
        "x_name", "x_souscripteur_id", "x_produit_id", "x_date_effet", "x_date_echeance", "x_prime_annuelle", "x_etat",
    ],
    "x_sinistre": [
        "x_name", "x_police_id", "x_assure_id", "x_garantie_id", "x_date_survenance", "x_montant_dommage",
        "x_indemnite", "x_etat",
    ],
}  # fmt: skip
SOUS_LISTES = {
    "x_produit": ("x_garantie_ids", LISTES["x_garantie"][1:], True),
    "x_police": ("x_sinistre_ids", ["x_name", "x_date_survenance", "x_indemnite", "x_etat"], False),
}
racine = env["ir.ui.menu"].create({"name": "Assurance", "sequence": 5})  # noqa: F821
for rang, (technique, titre) in enumerate(
    (("x_police", "Polices"), ("x_sinistre", "Sinistres"), ("x_produit", "Produits"), ("x_garantie", "Garanties"))
):
    champs = [champ for champ, *_ in MODELES[technique][2]]
    balises = "".join(f'<field name="{champ}"/>' for champ in LISTES[technique])
    entete = '<header><field name="x_etat" widget="statusbar" options="{\'clickable\': \'1\'}"/></header>'
    corps = "".join(
        f'<field name="{champ}"' + (' widget="many2many_tags"' if champ.endswith("_ids") else "") + "/>"
        for champ in champs
        if champ not in ("x_name", "x_etat")
    )
    sous_liste = ""
    if technique in SOUS_LISTES:
        champ, colonnes, modifiable = SOUS_LISTES[technique]
        lignes = "".join(f'<field name="{colonne}"/>' for colonne in colonnes)
        sous_liste = (
            f'<field name="{champ}"' + ("" if modifiable else ' readonly="1"') + "><list"
            + (' editable="bottom"' if modifiable else "") + f">{lignes}</list></field>"
        )  # fmt: skip
    suivi = MODELES[technique][1]
    vues = {
        "list": f'<list string="{titre}">{balises}</list>',
        "form": f'<form string="{titre}">{entete if suivi else ""}<sheet><div class="oe_title"><h1>'
        f'<field name="x_name" placeholder="{MODELES[technique][2][0][1]}"/></h1></div>'
        f"<group>{corps}</group>{sous_liste}</sheet>{'<chatter/>' if suivi else ''}</form>",
        "search": f'<search string="{titre}">'
        + "".join(f'<field name="{champ}"/>' for champ in LISTES[technique] if not champ.startswith("x_date"))
        + "</search>",
    }
    for sorte, arch in vues.items():
        env["ir.ui.view"].create(  # noqa: F821
            {"name": f"{technique}.{sorte}", "model": technique, "type": sorte, "arch": arch}
        )
    action = env["ir.actions.act_window"].create(  # noqa: F821
        {"name": titre, "res_model": technique, "view_mode": "list,form"}
    )
    env["ir.ui.menu"].create(  # noqa: F821
        {
            "name": titre,
            "parent_id": racine.id,
            "sequence": rang,
            "action": f"ir.actions.act_window,{action.id}",
        }
    )

env["res.partner"].create(  # noqa: F821
    [
        {"name": nom, "is_company": societe, "city": "Abidjan", "country_id": ci.id}
        for nom, societe in (
            ("Courtage Cocody", True),
            ("Garage du Carrefour Marcory", True),
            ("Clinique des Lauriers", True),
        )
    ]
)
env.cr.commit()  # noqa: F821
