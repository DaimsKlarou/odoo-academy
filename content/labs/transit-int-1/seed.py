"""État initial (exécuté par l'API). Données, montants et prestataires fictifs, jamais des tarifs réels."""

DOSSIER = "LT-2026-0118"
AUTRE = "LT-2026-0121"


def _creer(odoo, modele, lignes):
    return odoo.call(modele, "create", vals_list=lignes)


def _un(odoo, modele, domaine):
    return odoo.search_read(modele, domaine, ["id"], limit=1)[0]["id"]


def seed(odoo):
    tiers = _un(odoo, "account.account", [("code", "=", "473100")])
    charge = _un(odoo, "account.account", [("code", "=", "658800")])
    service = _un(odoo, "account.account", [("code", "=", "706100")])
    tva = _un(odoo, "account.tax", [("type_tax_use", "=", "sale"), ("amount", "=", 18)])
    sans = [[6, 0, []]]
    debours, surestaries, _honoraires = _creer(
        odoo,
        "product.product",
        [
            {
                "name": "Débours",
                "type": "service",
                "property_account_income_id": tiers,
                "property_account_expense_id": tiers,
                "taxes_id": sans,
                "supplier_taxes_id": sans,
            },
            {
                "name": "Surestaries à notre charge",
                "type": "service",
                "sale_ok": False,
                "property_account_expense_id": charge,
                "taxes_id": sans,
                "supplier_taxes_id": sans,
            },
            {
                "name": "Honoraires de transit",
                "type": "service",
                "purchase_ok": False,
                "property_account_income_id": service,
                "taxes_id": [[6, 0, [tva]]],
                "supplier_taxes_id": sans,
            },
        ],
    )

    client, voisin, _assureur, douane = _creer(
        odoo,
        "res.partner",
        [
            {"name": nom, "is_company": True, "city": ville}
            for nom, ville in (
                ("Comptoir Ménager de Tiébissou", "Tiébissou"),
                ("Papeterie des Lacs", "Yamoussoukro"),
                ("Assurances du Quai Nord", "Abidjan"),
                ("Bureau de douane (fictif)", "Abidjan"),
            )
        ],
    )
    armateur, manutention, camion = (
        _un(odoo, "res.partner", [("name", "=", nom)])
        for nom in ("Compagnie Maritime du Golfe", "Manutention du Quai Sud", "Transports du Canal")
    )

    commun = {
        "x_armateur_id": armateur,
        "x_navire": "MV Akwaba Star",
        "x_port_chargement": "Ningbo",
        "x_date_depart": "2026-08-28",
        "x_date_arrivee_prevue": "2026-10-01",
        "x_date_arrivee": "2026-10-02",
    }
    dossier, autre = _creer(
        odoo,
        "x_dossier",
        [
            {
                **commun,
                "x_name": DOSSIER,
                "x_client_id": client,
                "x_marchandise": "Ustensiles de cuisine, 480 cartons",
                "x_connaissement": "CMGNB2608118",
                "x_date_bae": "2026-10-13",
                "x_etat": "bae",
            },
            {
                **commun,
                "x_name": AUTRE,
                "x_client_id": voisin,
                "x_marchandise": "Papier, 22 palettes",
                "x_connaissement": "CMGNB2608121",
                "x_etat": "douane",
            },
        ],
    )
    conteneur = {"x_date_dechargement": "2026-10-03", "x_jours_franchise": 7}
    _creer(
        odoo,
        "x_conteneur",
        [
            {
                **conteneur,
                "x_name": "CMGU4471180",
                "x_dossier_id": dossier,
                "x_type": "40",
                "x_plomb": "NB55218",
                "x_colis": 480,
                "x_poids": 9_600,
                "x_volume": 58,
                "x_date_sortie": "2026-10-14",
            },
            {
                **conteneur,
                "x_name": "CMGU4471215",
                "x_dossier_id": autre,
                "x_type": "20",
                "x_plomb": "NB55260",
                "x_colis": 22,
                "x_poids": 18_000,
                "x_volume": 27,
            },
        ],
    )
    _creer(
        odoo,
        "x_document",
        [
            {"x_dossier_id": dossier, "x_etat": "recu", "x_type": sorte, "x_name": nom, "x_remarque": remarque}
            for sorte, nom, remarque in (
                ("facture", "FC-7731", "480 cartons à 45 000 FCFA l'un, fret et assurance compris"),
                ("colisage", "LC-7731", "480 cartons"),
                ("connaissement", "CMGNB2608118", "1 conteneur de 40 pieds, plomb NB55218"),
                ("declaration", "DEC-30412", False),
                ("bae", "BAE-30412", False),
                (
                    "assurance",
                    "AQN-2026-554",
                    "Assurances du Quai Nord. Base : valeur de la facture. Franchise : 165 000 FCFA par sinistre",
                ),
                ("autre", "Lettre de réserves du 14/10/2026", "Remise au transporteur le jour de la livraison"),
            )
        ],
    )
    _creer(
        odoo,
        "x_frais",
        [
            {
                "x_dossier_id": lie,
                "x_nature": nature,
                "x_name": nom,
                "x_prestataire_id": prestataire,
                "x_montant_estime": montant,
            }
            for lie, nature, nom, prestataire, montant in (
                (dossier, "fret", "Fret maritime", armateur, 3_200_000),
                (dossier, "droits", "Droits et taxes", douane, 4_100_000),
                (dossier, "manutention", "Manutention au port", manutention, 650_000),
                (dossier, "livraison", "Livraison à Tiébissou", camion, 280_000),
                (autre, "fret", "Fret maritime", armateur, 2_800_000),
                (autre, "manutention", "Manutention au port", manutention, 420_000),
            )
        ],
    )

    pieces = _creer(
        odoo,
        "account.move",
        [
            {
                "move_type": sorte,
                "partner_id": prestataire,
                "ref": reference,
                "invoice_date": jour,
                "date": jour,
                "invoice_line_ids": [
                    [0, 0, {"product_id": article, "name": libelle, "price_unit": montant, "tax_ids": sans}]
                ],
            }
            for sorte, prestataire, reference, jour, article, libelle, montant in (
                ("in_invoice", armateur, "CMG-8841", "2026-10-05", debours, f"Dossier {DOSSIER} : fret", 3_350_000),
                ("in_invoice", armateur, "CMG-8850", "2026-10-05", debours, f"Dossier {AUTRE} : fret", 2_900_000),
                (
                    "in_invoice",
                    douane,
                    "LIQ-30412",
                    "2026-10-12",
                    debours,
                    f"Dossier {DOSSIER} : droits et taxes",
                    4_260_000,
                ),
                (
                    "in_invoice",
                    manutention,
                    "MQS-5527",
                    "2026-10-13",
                    debours,
                    f"Dossier {DOSSIER} : manutention",
                    730_000,
                ),
                (
                    "in_refund",
                    manutention,
                    "MQS-A071",
                    "2026-10-19",
                    debours,
                    f"Dossier {DOSSIER} : avoir sur MQS-5527, une opération comptée deux fois",
                    80_000,
                ),
                (
                    "in_invoice",
                    camion,
                    "TDC-1190",
                    "2026-10-15",
                    debours,
                    f"Dossier {DOSSIER} : livraison à Tiébissou",
                    310_000,
                ),
                (
                    "in_invoice",
                    armateur,
                    "CMG-9013",
                    "2026-10-23",
                    surestaries,
                    f"Dossier {DOSSIER} : surestaries, conteneur CMGU4471180",
                    240_000,
                ),
            )
        ],
    )
    odoo.call("account.move", "action_post", ids=pieces)

    for corps in (
        "Livraison faite chez le client le 14/10/2026. Plomb NB55218 intact à l'ouverture.",
        "Constat signé avec le client et l'expert : 480 cartons attendus, 468 comptés. Parmi les 468, 30 cartons sont "
        "abîmés : 20 sont détruits, 10 peuvent être revendus à la moitié de leur valeur.",
        "Conteneur vide rendu au parc de la compagnie le 22/10/2026.",
    ):
        odoo.call("x_dossier", "message_post", ids=[dossier], body=corps, message_type="comment")
