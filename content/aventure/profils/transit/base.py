# Base saine du profil « transit », exécutée une fois dans `odoo shell` (Odoo 19). Toutes les données sont fictives.
# Odoo n'a pas d'application de transit : ce script en crée une petite, avec des modèles et des champs « x_ » comme
# le ferait un intégrateur sans code. Elle contient un vocabulaire et quelques prestataires, aucun dossier : chaque
# lab injecte les siens par l'API (seed.py). Délais et montants y sont fictifs, jamais des tarifs réels.
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Lagune Transit SARL",
        "street": "Boulevard du Port",
        "city": "Abidjan",
        "country_id": ci.id,
        "phone": "+225 27 20 00 00 30",
    }
)
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

SELECTIONS = {
    ("x_dossier", "x_etat"): [
        ("ouvert", "Ouvert"),
        ("mer", "En mer"),
        ("arrive", "Arrivé au port"),
        ("douane", "En douane"),
        ("bae", "Bon à enlever"),
        ("livre", "Livré"),
        ("clos", "Clos"),
    ],
    ("x_conteneur", "x_type"): [
        ("20", "20 pieds"),
        ("40", "40 pieds"),
        ("40hc", "40 pieds grande hauteur"),
    ],
    ("x_document", "x_type"): [
        ("facture", "Facture commerciale"),
        ("colisage", "Liste de colisage"),
        ("connaissement", "Connaissement"),
        ("fdi", "FDI"),
        ("bsc", "BSC"),
        ("rfcv", "RFCV"),
        ("declaration", "Déclaration en douane"),
        ("bae", "Bon à enlever"),
        ("assurance", "Certificat d'assurance"),
        ("autre", "Autre"),
    ],
    ("x_document", "x_etat"): [
        ("attendu", "Attendu"),
        ("recu", "Reçu"),
        ("corriger", "À corriger"),
    ],
    ("x_frais", "x_nature"): [
        ("fret", "Fret maritime"),
        ("assurance", "Assurance"),
        ("droits", "Droits et taxes de douane"),
        ("manutention", "Manutention et port"),
        ("surestaries", "Surestaries et détention"),
        ("transit", "Honoraires de transit"),
        ("livraison", "Livraison"),
        ("autre", "Autre"),
    ],
}
# modèle : (libellé, suivi des messages, [(champ, libellé, type, modèle lié, obligatoire)])
MODELES = {
    "x_dossier": (
        "Dossier d'importation",
        True,
        [
            ("x_name", "Numéro de dossier", "char", None, True),
            ("x_client_id", "Client importateur", "many2one", "res.partner", True),
            ("x_expediteur_id", "Expéditeur", "many2one", "res.partner", False),
            ("x_marchandise", "Marchandise", "char", None, False),
            ("x_armateur_id", "Compagnie maritime", "many2one", "res.partner", False),
            ("x_navire", "Navire", "char", None, False),
            ("x_connaissement", "Numéro de connaissement", "char", None, False),
            ("x_incoterm_id", "Incoterm", "many2one", "account.incoterms", False),
            ("x_lieu_incoterm", "Lieu de l'incoterm", "char", None, False),
            ("x_port_chargement", "Port de chargement", "char", None, False),
            ("x_date_depart", "Départ du navire", "date", None, False),
            ("x_date_arrivee_prevue", "Arrivée prévue", "date", None, False),
            ("x_date_arrivee", "Arrivée réelle", "date", None, False),
            ("x_date_bae", "Bon à enlever obtenu le", "date", None, False),
            ("x_date_livraison", "Livraison au client", "date", None, False),
            ("x_achat_id", "Commande d'achat", "many2one", "purchase.order", False),
            ("x_etat", "État", "selection", None, True),
        ],
    ),
    "x_conteneur": (
        "Conteneur",
        False,
        [
            ("x_name", "Numéro de conteneur", "char", None, True),
            ("x_dossier_id", "Dossier", "many2one", "x_dossier", True),
            ("x_type", "Type", "selection", None, False),
            ("x_plomb", "Plomb", "char", None, False),
            ("x_colis", "Nombre de colis", "integer", None, False),
            ("x_poids", "Poids brut (kg)", "float", None, False),
            ("x_volume", "Volume (m³)", "float", None, False),
            ("x_date_dechargement", "Déchargé du navire le", "date", None, False),
            ("x_date_sortie", "Sorti du port le", "date", None, False),
            ("x_date_retour", "Vide rendu le", "date", None, False),
            ("x_jours_franchise", "Jours de franchise", "integer", None, False),
        ],
    ),
    "x_document": (
        "Document d'importation",
        False,
        [
            ("x_name", "Référence", "char", None, True),
            ("x_dossier_id", "Dossier", "many2one", "x_dossier", True),
            ("x_type", "Type de document", "selection", None, True),
            ("x_etat", "État", "selection", None, True),
            ("x_date_reception", "Reçu le", "date", None, False),
            ("x_remarque", "Remarque", "char", None, False),
        ],
    ),
    "x_frais": (
        "Frais du dossier",
        False,
        [
            ("x_name", "Libellé", "char", None, True),
            ("x_dossier_id", "Dossier", "many2one", "x_dossier", True),
            ("x_nature", "Nature", "selection", None, True),
            ("x_prestataire_id", "Prestataire", "many2one", "res.partner", False),
            ("x_montant_estime", "Montant estimé", "float", None, False),
            ("x_montant_reel", "Montant réel", "float", None, False),
            ("x_piece", "Pièce justificative", "char", None, False),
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
    ("x_dossier", "x_conteneur_ids", ("x_conteneur", "x_dossier_id", "Conteneurs")),
    ("x_dossier", "x_document_ids", ("x_document", "x_dossier_id", "Documents")),
    ("x_dossier", "x_frais_ids", ("x_frais", "x_dossier_id", "Frais")),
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
for technique, defaut in (("x_dossier", "ouvert"), ("x_document", "attendu")):
    env["ir.default"].set(technique, "x_etat", defaut)  # noqa: F821

LISTES = {
    "x_dossier": [
        "x_name", "x_client_id", "x_marchandise", "x_navire", "x_connaissement", "x_date_arrivee_prevue",
        "x_date_arrivee", "x_etat",
    ],
    "x_conteneur": [
        "x_name", "x_dossier_id", "x_type", "x_plomb", "x_colis", "x_poids", "x_volume", "x_date_dechargement",
        "x_jours_franchise", "x_date_sortie", "x_date_retour",
    ],
    "x_document": ["x_dossier_id", "x_type", "x_name", "x_etat", "x_date_reception", "x_remarque"],
    "x_frais": [
        "x_dossier_id", "x_nature", "x_name", "x_prestataire_id", "x_montant_estime", "x_montant_reel", "x_piece",
    ],
}  # fmt: skip
ONGLETS = {
    "x_conteneur_ids": ("Conteneurs", "x_conteneur"),
    "x_document_ids": ("Documents", "x_document"),
    "x_frais_ids": ("Frais", "x_frais"),
}
racine = env["ir.ui.menu"].create({"name": "Transit", "sequence": 5})  # noqa: F821
for rang, (technique, titre) in enumerate(
    (("x_dossier", "Dossiers"), ("x_conteneur", "Conteneurs"), ("x_document", "Documents"), ("x_frais", "Frais"))
):
    champs = [champ for champ, *_ in MODELES[technique][2]]
    balises = "".join(f'<field name="{champ}"/>' for champ in LISTES[technique])
    entete = '<header><field name="x_etat" widget="statusbar" options="{\'clickable\': \'1\'}"/></header>'
    corps = "".join(
        f'<field name="{champ}"' + (' widget="many2many_tags"' if champ.endswith("_ids") else "") + "/>"
        for champ in champs
        if champ != "x_name" and not (champ == "x_etat" and MODELES[technique][1])
    )
    onglets = ""
    if technique == "x_dossier":
        for champ, (libelle, lie) in ONGLETS.items():
            colonnes = "".join(f'<field name="{colonne}"/>' for colonne in LISTES[lie] if colonne != "x_dossier_id")
            liste = f'<list editable="bottom">{colonnes}</list>'
            onglets += f'<page string="{libelle}"><field name="{champ}">{liste}</field></page>'
        onglets = f"<notebook>{onglets}</notebook>"
    suivi = MODELES[technique][1]
    vues = {
        "list": f'<list string="{titre}">{balises}</list>',
        "form": f'<form string="{titre}">{entete if suivi else ""}<sheet><div class="oe_title"><h1>'
        f'<field name="x_name" placeholder="{MODELES[technique][2][0][1]}"/></h1></div>'
        f"<group>{corps}</group>{onglets}</sheet>{'<chatter/>' if suivi else ''}</form>",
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
        {"name": nom, "is_company": True, "city": "Abidjan", "country_id": ci.id}
        for nom in ("Compagnie Maritime du Golfe", "Manutention du Quai Sud", "Transports du Canal")
    ]
)
env.cr.commit()  # noqa: F821
