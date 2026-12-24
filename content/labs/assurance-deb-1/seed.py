"""Scénario assurance-deb-1 (injecté par l'API) : trois assurés, dont un avec une prime payée en partie seulement."""

CONDITIONS_SANTE = (
    "Les plafonds s'entendent par assuré et par année de contrat.\n"
    "Délai de carence : premier jour couvert = date d'effet + nombre de jours de carence."
)


def _ids(odoo, model, domain):
    return [r["id"] for r in odoo.search_read(model, domain, ["id"], order="id")]


def _creer(odoo, model, *valeurs):
    return odoo.call(model, "create", vals_list=list(valeurs))


def _garantie(nom, taux, franchise=0, plafond=0, carence=0):
    return (0, 0, {"x_name": nom, "x_taux": taux, "x_franchise": franchise, "x_plafond": plafond,
                   "x_carence_jours": carence})  # fmt: skip


def _payer(odoo, facture, montant, jour, banque):
    contexte = {"active_model": "account.move", "active_ids": [facture]}
    assistant = odoo.call(
        "account.payment.register",
        "create",
        vals_list=[{"journal_id": banque, "amount": montant, "payment_date": jour}],
        context=contexte,
    )
    odoo.call("account.payment.register", "action_create_payments", ids=assistant, context=contexte)


def seed(odoo):
    [banque] = odoo.search_read("account.journal", [("type", "=", "bank")], ["default_account_id"], limit=1)
    modes = _ids(odoo, "account.payment.method.line", [("journal_id", "=", banque["id"])])
    # Compte de banque lui-même : une prime encaissée s'affiche « Payé », sans attendre de rapprochement.
    odoo.call(
        "account.payment.method.line", "write", ids=modes,
        vals={"payment_account_id": banque["default_account_id"][0]},
    )  # fmt: skip

    article = _creer(
        odoo, "product.product",
        {"name": "Prime d'assurance", "type": "service", "list_price": 0, "taxes_id": [(6, 0, [])]},
    )[0]  # fmt: skip
    ancien, auto, sante = _creer(
        odoo,
        "x_produit",
        {
            "x_name": "Auto Essentiel (ancienne formule)",
            "x_branche": "auto",
            "x_article_id": article,
            "x_garantie_ids": [_garantie("Responsabilité civile", 100), _garantie("Bris de glace", 100, 40000, 200000)],
        },
        {
            "x_name": "Auto Tranquillité",
            "x_branche": "auto",
            "x_article_id": article,
            "x_conditions": "La franchise reste à la charge de l'assuré, à chaque sinistre.",
            "x_garantie_ids": [
                _garantie("Responsabilité civile", 100),
                _garantie("Bris de glace", 100, 25000, 300000),
                _garantie("Incendie", 100, 50000, 5000000),
            ],
        },
        {
            "x_name": "Santé Équilibre",
            "x_branche": "sante",
            "x_article_id": article,
            "x_conditions": CONDITIONS_SANTE,
            "x_garantie_ids": [
                _garantie("Consultation", 80, 0, 400000, 0),
                _garantie("Optique", 80, 0, 100000, 90),
                _garantie("Hospitalisation", 90, 0, 3000000, 30),
            ],
        },
    )
    abo, lago, ekra, tape, zadi = _creer(
        odoo, "res.partner",
        *({"name": nom, "city": "Abidjan"} for nom in (
            "Ghislaine Abo", "Bertin Lago", "Solange Ekra", "Rodrigue Tapé", "Noëlle Zadi")),
    )  # fmt: skip
    [imprimerie] = _creer(
        odoo, "res.partner", {"name": "Imprimerie Trait Fin", "is_company": True, "city": "Abidjan"}
    )

    def police(numero, produit, souscripteur, assures, effet, echeance, prime, **autres):
        return {
            "x_name": numero,
            "x_produit_id": produit,
            "x_souscripteur_id": souscripteur,
            "x_assure_ids": [(6, 0, assures)],
            "x_date_effet": effet,
            "x_date_echeance": echeance,
            "x_prime_annuelle": prime,
            "x_etat": "vigueur",
            **autres,
        }

    _creer(
        odoo,
        "x_police",
        police("POL-AUTO-0188", ancien, abo, [abo], "2025-03-01", "2026-02-28", 210000, x_etat="resiliee",
               x_date_resiliation="2026-02-28", x_motif_resiliation="Changement de formule"),
        police("POL-AUTO-0412", auto, abo, [abo], "2026-03-01", "2027-02-28", 240000, x_capital=6500000),
        police("POL-SAN-0977", sante, lago, [lago], "2025-12-01", "2027-11-30", 360000),
        police("POL-SAN-1043", sante, imprimerie, [tape, ekra, zadi], "2026-11-01", "2027-10-31", 1080000),
    )  # fmt: skip

    # (client, police, libellé de la période, date, montant, montant versé)
    primes = (
        (abo, "POL-AUTO-0188", "du 01/03/2025 au 28/02/2026", "2025-02-25", 210000, 210000),
        (lago, "POL-SAN-0977", "du 01/12/2025 au 30/11/2026", "2025-11-28", 360000, 360000),
        (abo, "POL-AUTO-0412", "du 01/03/2026 au 28/02/2027", "2026-02-24", 240000, 240000),
        (imprimerie, "POL-SAN-1043", "du 01/11/2026 au 31/10/2027", "2026-10-28", 1080000, 1080000),
        (lago, "POL-SAN-0977", "du 01/12/2026 au 30/11/2027", "2026-12-01", 360000, 100000),
    )
    for client, numero, periode, jour, montant, verse in primes:
        [facture] = _creer(
            odoo,
            "account.move",
            {
                "move_type": "out_invoice",
                "partner_id": client,
                "invoice_date": jour,
                "ref": numero,
                "invoice_line_ids": [
                    (0, 0, {
                        "product_id": article,
                        "name": f"Prime {numero}, {periode}",
                        "price_unit": montant,
                        "tax_ids": [(6, 0, [])],
                    })
                ],
            },
        )  # fmt: skip
        odoo.call("account.move", "action_post", ids=[facture])
        _payer(odoo, facture, verse, jour, banque["id"])
