"""État initial (exécuté par l'API). Données fictives ; aucune cause de décès, aucune donnée médicale."""

MOIS = {"10": "octobre", "11": "novembre", "12": "décembre"}


def _creer(odoo, modele, lignes):
    return odoo.call(modele, "create", vals_list=lignes)


def _ids(odoo, modele, domaine, **options):
    return [x["id"] for x in odoo.search_read(modele, domaine, ["id"], **options)]


def seed(odoo):
    # La facturation automatique dépend de la date du jour : elle est suspendue (le ticket le dit).
    taches = odoo.search_read(
        "ir.model.data", [("module", "=", "sale_subscription"), ("model", "=", "ir.cron")], ["res_id"]
    )
    odoo.call("ir.cron", "write", ids=[x["res_id"] for x in taches], vals={"active": False})

    # Comptes en suspens de la banque : sans eux, un paiement ne crée aucune écriture.
    [banque] = _ids(odoo, "account.journal", [("type", "=", "bank")], limit=1)
    for sens, code in (("inbound", "521003"), ("outbound", "521004")):
        [compte] = _ids(odoo, "account.account", [("code", "=", code)], limit=1)
        lignes = _ids(
            odoo, "account.payment.method.line", [("journal_id", "=", banque), ("payment_type", "=", sens)]
        )
        odoo.call("account.payment.method.line", "write", ids=lignes, vals={"payment_account_id": compte})

    noms = ["Paul Ettien", "Rose Ettien", "Luc Ettien", "Bernard Ettien"]
    paul, rose, luc, _bernard = _creer(odoo, "res.partner", [{"name": nom, "city": "Abidjan"} for nom in noms])
    [article] = _creer(
        odoo,
        "product.product",
        [
            {
                "name": "Prime mensuelle Vie Sérénité",
                "type": "service",
                "recurring_invoice": True,
                "list_price": 25_000,
                "taxes_id": [[6, 0, []]],
            }
        ],
    )
    vie, habitation = _creer(
        odoo,
        "x_produit",
        [
            {
                "x_name": "Vie Sérénité",
                "x_branche": "vie",
                "x_article_id": article,
                "x_conditions": "1) Au décès de l'assuré, le capital est versé aux bénéficiaires désignés sur la "
                "police, à parts égales.\n"
                "2) Pièces prévues : acte de décès, original de la police, pièce d'identité et RIB de chaque "
                "bénéficiaire. Le dossier est complet le jour où la dernière de ces pièces est reçue.\n"
                "3) Le contrat prend fin le jour du décès. La prime du mois du décès reste acquise ; celles des mois "
                "suivants ne sont pas dues.",
            },
            {
                "x_name": "Multirisque Habitation",
                "x_branche": "habitation",
                "x_conditions": "Au décès du souscripteur, le contrat continue au profit des héritiers.",
            },
        ],
    )
    _creer(
        odoo,
        "x_garantie",
        [
            {"x_name": "Capital décès", "x_produit_id": vie, "x_taux": 100, "x_plafond": 0},
            {"x_name": "Capital au terme", "x_produit_id": vie, "x_taux": 100, "x_plafond": 0},
            {"x_name": "Incendie", "x_produit_id": habitation, "x_taux": 100, "x_franchise": 150_000},
        ],
    )

    # Abonnement mensuel, facturé d'octobre à décembre 2026.
    mensuel = _ids(odoo, "sale.subscription.plan", [("billing_period_unit", "=", "month")], limit=1) or _creer(
        odoo, "sale.subscription.plan", [{"name": "Mensuel", "billing_period_value": 1, "billing_period_unit": "month"}]
    )
    [abonnement] = _creer(
        odoo,
        "sale.order",
        [
            {
                "partner_id": paul,
                "plan_id": mensuel[0],
                "start_date": "2026-10-01",
                "client_order_ref": "VIE-2024-0118",
                "order_line": [[0, 0, {"product_id": article, "product_uom_qty": 1, "price_unit": 25_000}]],
            }
        ],
    )
    odoo.call("sale.order", "action_confirm", ids=[abonnement])
    [ligne] = _ids(odoo, "sale.order.line", [("order_id", "=", abonnement)])
    factures = _creer(
        odoo,
        "account.move",
        [
            {
                "move_type": "out_invoice",
                "partner_id": paul,
                "invoice_date": f"2026-{mois}-01",
                "invoice_origin": "VIE-2024-0118",
                "invoice_line_ids": [
                    [
                        0,
                        0,
                        {
                            "product_id": article,
                            "name": f"Prime {MOIS[mois]} 2026, police VIE-2024-0118",
                            "price_unit": 25_000,
                            "tax_ids": [[6, 0, []]],
                            "sale_line_ids": [[6, 0, [ligne]]],
                        },
                    ]
                ],
            }
            for mois in MOIS
        ],
    )
    odoo.call("account.move", "action_post", ids=factures)
    odoo.call("sale.order", "write", ids=[abonnement], vals={"next_invoice_date": "2027-01-01"})
    for facture, jour in zip(factures[:2], ("2026-10-02", "2026-11-02"), strict=True):
        contexte = {"active_model": "account.move", "active_ids": [facture]}
        assistant = _creer_contexte(odoo, {"payment_date": jour, "journal_id": banque}, contexte)
        odoo.call("account.payment.register", "action_create_payments", ids=assistant, context=contexte)

    police_vie, _police_habitation = _creer(
        odoo,
        "x_police",
        [
            {
                "x_name": "VIE-2024-0118",
                "x_produit_id": vie,
                "x_souscripteur_id": paul,
                "x_assure_ids": [[6, 0, [paul]]],
                "x_beneficiaire_ids": [[6, 0, [rose, luc]]],
                "x_date_effet": "2024-02-01",
                "x_date_echeance": "2034-01-31",
                "x_capital": 10_000_000,
                "x_prime_annuelle": 300_000,
                "x_abonnement_id": abonnement,
                "x_etat": "vigueur",
            },
            {
                "x_name": "HAB-2025-0063",
                "x_produit_id": habitation,
                "x_souscripteur_id": paul,
                "x_assure_ids": [[6, 0, [paul]]],
                "x_date_effet": "2026-06-01",
                "x_date_echeance": "2027-05-31",
                "x_capital": 30_000_000,
                "x_prime_annuelle": 150_000,
                "x_etat": "vigueur",
            },
        ],
    )
    _creer(
        odoo,
        "x_sinistre",
        [
            {
                "x_name": "SIN-2026-0340",
                "x_police_id": police_vie,
                "x_assure_id": paul,
                "x_date_survenance": "2026-10-12",
                "x_date_declaration": "2026-11-03",
                "x_circonstances": "Décès de l'assuré, déclaré par Mme Rose Ettien.",
                "x_pieces": "05/11/2026 : acte de décès, original de la police.\n"
                "12/11/2026 : pièce d'identité et RIB de Mme Rose Ettien.\n"
                "24/11/2026 : pièce d'identité de M. Luc Ettien.\n"
                "26/11/2026 : RIB de M. Luc Ettien.\n"
                "01/12/2026 : lettre de M. Bernard Ettien, frère de l'assuré, qui demande une part du capital.",
                "x_etat": "instruction",
            }
        ],
    )


def _creer_contexte(odoo, valeurs, contexte):
    return odoo.call("account.payment.register", "create", vals_list=[valeurs], context=contexte)
