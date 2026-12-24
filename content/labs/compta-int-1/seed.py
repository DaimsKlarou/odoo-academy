# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives. Tout se passe en 2025 : aucune date ne dépend du jour où le lab est ouvert.
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Baobab Ingénierie Conseil",
        "street": "Boulevard Latrille",
        "city": "Abidjan",
        "country_id": ci.id,
    }
)
# Plan comptable ivoirien SYSCOHADA (XOF, TVA 18 %), avant toute écriture.
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Partner = env["res.partner"]  # noqa: F821
Move = env["account.move"]  # noqa: F821
Journal = env["account.journal"]  # noqa: F821


def compte(code):
    return env["account.account"].search([("code", "=", code)], limit=1)  # noqa: F821


banque = Journal.search([("type", "=", "bank"), ("company_id", "=", company.id)], limit=1)
banque.inbound_payment_method_line_ids.payment_account_id = compte("521003")
banque.outbound_payment_method_line_ids.payment_account_id = compte("521004")

usd = env.ref("base.USD")  # noqa: F821
usd.active = True
env["res.currency.rate"].search([("currency_id", "=", usd.id)]).unlink()  # noqa: F821
for jour, cours in (("2025-01-01", 610.0), ("2025-10-01", 600.0)):
    env["res.currency.rate"].create(  # noqa: F821
        {"currency_id": usd.id, "company_id": company.id, "name": jour, "inverse_company_rate": cours}
    )


def tiers(name, **values):
    return Partner.create({"name": name, "is_company": True, "city": "Abidjan", "country_id": ci.id, **values})


def piece(move_type, partner, jour, montant, libelle, code, **values):
    ligne = {"name": libelle, "price_unit": montant, "account_id": compte(code).id}
    if values.pop("sans_taxe", False):
        ligne["tax_ids"] = [(5, 0, 0)]
    move = Move.create(
        {
            "move_type": move_type,
            "partner_id": partner.id,
            "invoice_date": jour,
            "date": jour,
            "invoice_line_ids": [(0, 0, ligne)],
            **values,
        }
    )
    move.action_post()
    return move


def regler(move, jour):
    contexte = {"active_model": "account.move", "active_ids": move.ids}
    assistant = env["account.payment.register"].with_context(**contexte).create({"payment_date": jour})  # noqa: F821
    assistant.action_create_payments()


def operation(jour, libelle, debit, credit, montant):
    move = Move.create(
        {
            "move_type": "entry",
            "date": jour,
            "ref": libelle,
            "line_ids": [
                (0, 0, {"name": libelle, "account_id": compte(debit).id, "debit": montant}),
                (0, 0, {"name": libelle, "account_id": compte(credit).id, "credit": montant}),
            ],
        }
    )
    move.action_post()


operation("2025-01-02", "Apport en capital", "521001", "101300", 15_000_000)

# Honoraires de l'année : 58 000 000 F HT.
for nom, jour, montant, libelle in (
    ("Promotion Immobilière Ébrié", "2025-03-28", 18_000_000, "Étude de structure, immeuble R+6"),
    ("Coopérative Agricole de Dabou", "2025-07-18", 24_500_000, "Maîtrise d'œuvre, entrepôt"),
    ("Clinique Sainte-Aurore", "2025-11-28", 15_500_000, "Diagnostic technique du bâtiment"),
):
    facture = piece("out_invoice", tiers(nom), jour, montant, libelle, "706100")
    if montant != 15_500_000:
        regler(facture, jour)

# Charges de l'année.
bailleur = piece(
    "in_invoice",
    tiers("SCI Les Palmes"),
    "2025-01-05",
    9_600_000,
    "Loyer 2025",
    "622200",
    ref="SP-2025",
    sans_taxe=True,
)
regler(bailleur, "2025-01-15")
operation("2025-12-23", "Salaires de l'exercice 2025", "661100", "422000", 21_000_000)

# 1. Un serveur au bilan, sans fiche d'immobilisation.
bureautique = tiers("Bureautique du Banco")
serveur = piece("in_invoice", bureautique, "2025-07-01", 5_400_000, "Serveur et onduleur", "244200", ref="BB-0725")
regler(serveur, "2025-07-10")

# 2. Une facture en dollars restée ouverte. Le cours du jour du virement (615) n'est pas saisi.
piece(
    "in_invoice",
    tiers("Nordlys Software", city="Oslo", country_id=env.ref("base.no").id),  # noqa: F821
    "2025-10-15",
    10_000,
    "Licence de calcul de structure",
    "634300",
    ref="NS-88120",
    currency_id=usd.id,
    sans_taxe=True,
)

# 3. La même facture de ménage saisie deux fois : une fois par la comptable, une fois par le stagiaire.
menage = tiers("Éclat Services")
bonne = piece("in_invoice", menage, "2025-12-05", 300_000, "Entretien des bureaux, décembre", "624300", ref="ES-1147")
regler(bonne, "2025-12-12")
piece("in_invoice", menage, "2025-12-05", 300_000, "Ménage des bureaux 12/2025", "624300", ref="ES 1147 bis")
env.cr.commit()  # noqa: F821
