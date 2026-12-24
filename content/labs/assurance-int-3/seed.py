"""Portefeuille d'impayés, situation au 30/11/2026 : huit polices, un paiement non rapproché, une mise en demeure, un
accord d'échelonnement, un contrat vie. Toutes les données sont fictives."""

# numéro, branche, souscripteur, échéance de la prime, montant
POLICES = [
    ("AU-1101", "auto", "Serge Adou", "2026-11-12", 180_000),
    ("HA-1102", "habitation", "Rokia Sanogo", "2026-10-20", 96_000),
    ("AU-1103", "auto", "Navettes du Belvédère", "2026-09-10", 420_000),
    ("AU-1104", "auto", "Aimé Tanoh", "2026-09-05", 150_000),
    ("HA-1105", "habitation", "Aimé Tanoh", "2026-10-25", 150_000),
    ("HA-1106", "habitation", "Pâtisserie des Acacias", "2026-09-15", 210_000),
    ("SA-1107", "sante", "Clarisse Boni", "2026-10-05", 260_000),
    ("VI-1108", "vie", "Paul Essoh", "2026-09-20", 60_000),
]
SOCIETES = ("Navettes du Belvédère", "Pâtisserie des Acacias")
PRODUITS = {
    "auto": "Auto Sérénité",
    "habitation": "Habitation Lagune",
    "sante": "Santé Famille",
    "vie": "Épargne Avenir",
}
ABONNES = ("AU-1101", "HA-1102", "AU-1103")
MESSAGES = {
    "HA-1102": "Appel du 12/11/2026 : la cliente demande un délai. Aucun accord donné.",
    "AU-1103": "Mise en demeure envoyée le 15/10/2026 par lettre recommandée, accusé de réception classé au dossier.",
    "HA-1106": "Appel du 06/11/2026 : le gérant promet de passer à l'agence. Courrier de mise en demeure à préparer.",
    "SA-1107": "Accord d'échelonnement signé par la direction le 28/10/2026, valable jusqu'au 31/01/2027.",
}


def _create(odoo, model, vals_list):
    return odoo.call(model, "create", vals_list=vals_list)


def seed(odoo):
    noms = list(dict.fromkeys(p[2] for p in POLICES))
    clients = dict(
        zip(
            noms,
            _create(odoo, "res.partner", [{"name": n, "is_company": n in SOCIETES, "city": "Abidjan"} for n in noms]),
            strict=True,
        )
    )
    article = _create(
        odoo,
        "product.product",
        [{"name": "Prime d'assurance", "type": "service", "recurring_invoice": True, "taxes_id": [[6, 0, []]]}],
    )[0]
    produits = dict(
        zip(
            PRODUITS,
            _create(
                odoo,
                "x_produit",
                [{"x_name": nom, "x_branche": code, "x_article_id": article} for code, nom in PRODUITS.items()],
            ),
            strict=True,
        )
    )

    # Délai de résiliation automatique très long : aucune tâche planifiée ne doit agir à la place de l'apprenant.
    plan = _create(
        odoo,
        "sale.subscription.plan",
        [
            {
                "name": "Prime annuelle",
                "billing_period_value": 1,
                "billing_period_unit": "year",
                "auto_close_limit": 9999,
            }
        ],
    )[0]
    par_numero = {p[0]: p for p in POLICES}
    commandes = _create(
        odoo,
        "sale.order",
        [
            {
                "partner_id": clients[par_numero[numero][2]],
                "client_order_ref": numero,
                "plan_id": plan,
                "start_date": par_numero[numero][3],
                "order_line": [
                    [0, 0, {"product_id": article, "price_unit": par_numero[numero][4], "tax_ids": [[6, 0, []]]}]
                ],
            }
            for numero in ABONNES
        ],
    )
    odoo.call("sale.order", "action_confirm", ids=commandes)
    abonnements = dict(zip(ABONNES, commandes, strict=True))

    polices = _create(
        odoo,
        "x_police",
        [
            {
                "x_name": numero,
                "x_produit_id": produits[branche],
                "x_souscripteur_id": clients[nom],
                "x_assure_ids": [[6, 0, [clients[nom]]]],
                "x_date_effet": echeance.replace("2026", "2025"),
                "x_date_echeance": echeance.replace("2026", "2027"),
                "x_etat": "vigueur",
                "x_prime_annuelle": prime,
                "x_abonnement_id": abonnements.get(numero, False),
            }
            for numero, branche, nom, echeance, prime in POLICES
        ],
    )
    for numero, police in zip(par_numero, polices, strict=True):
        if numero in MESSAGES:
            odoo.call("x_police", "message_post", ids=[police], body=MESSAGES[numero])

    factures = _create(
        odoo,
        "account.move",
        [
            {
                "move_type": "out_invoice",
                "partner_id": clients[nom],
                "ref": numero,
                "invoice_date": echeance,
                "invoice_date_due": echeance,
                "invoice_line_ids": [
                    [
                        0,
                        0,
                        {
                            "product_id": article,
                            "name": f"Prime annuelle, police {numero}",
                            "price_unit": prime,
                            "tax_ids": [[6, 0, []]],
                            "subscription_id": abonnements.get(numero, False),
                        },
                    ]
                ],
            }
            for numero, _branche, nom, echeance, prime in POLICES
        ],
    )
    odoo.call("account.move", "action_post", ids=factures)
    # Après la validation, qui recalcule cette date : l'année est déjà facturée, rien à émettre avant 2027.
    for numero, commande in abonnements.items():
        prochaine = par_numero[numero][3].replace("2026", "2027")
        odoo.call("sale.order", "write", ids=[commande], vals={"next_invoice_date": prochaine})

    # Paiement reçu, jamais rattaché : deux factures du même montant, seul le Mémo désigne la bonne police.
    banque = odoo.search_read("account.journal", [("type", "=", "bank")], ["id"], limit=1)[0]["id"]
    for code, sens in (("521003", "inbound"), ("521004", "outbound")):
        compte = odoo.search_read("account.account", [("code", "=", code)], ["id"], limit=1)[0]["id"]
        modes = odoo.search_read(
            "account.payment.method.line", [("journal_id", "=", banque), ("payment_type", "=", sens)], ["id"]
        )
        odoo.call(
            "account.payment.method.line", "write", ids=[m["id"] for m in modes], vals={"payment_account_id": compte}
        )
    paiement = _create(
        odoo,
        "account.payment",
        [
            {
                "payment_type": "inbound",
                "partner_type": "customer",
                "partner_id": clients["Aimé Tanoh"],
                "amount": 150_000,
                "date": "2026-09-21",
                "memo": "Virement reçu, prime AU-1104",
                "journal_id": banque,
            }
        ],
    )
    odoo.call("account.payment", "action_post", ids=paiement)
