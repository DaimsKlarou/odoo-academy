# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives et administratives : aucun acte, aucun patient, aucune donnée médicale.
# Pièges voulus et calculs : voir l'en-tête de solve.py.
from datetime import date, timedelta

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write({"name": "Clinique de l'Anse Bleue", "street": "Rue des Quais", "city": "Abidjan", "country_id": ci.id})
# Plan comptable ivoirien SYSCOHADA (XOF), avant toute écriture.
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

Partner = env["res.partner"]  # noqa: F821
Move = env["account.move"]  # noqa: F821
Payment = env["account.payment"]  # noqa: F821
Journal = env["account.journal"]  # noqa: F821
Account = env["account.account"]  # noqa: F821
Users = env["res.users"].with_context(no_reset_password=True)  # noqa: F821

ARRETE = date(2026, 6, 30)

# --- Banque et journaux de vente, un par type de payeur --------------------------------------------------------------
banque = Journal.search([("type", "=", "bank"), ("company_id", "=", company.id)], limit=1)
entrant = Account.search([("code", "=", "521003")], limit=1)
banque.inbound_payment_method_line_ids.payment_account_id = entrant
organismes = Journal.search([("type", "=", "sale"), ("company_id", "=", company.id)], limit=1)
organismes.write({"name": "Factures organismes", "code": "FORG"})
compte_ventes = organismes.default_account_id
entreprises = Journal.create(
    {"name": "Factures entreprises", "code": "FENT", "type": "sale", "default_account_id": compte_ventes.id}
)
particuliers = Journal.create(
    {"name": "Factures particuliers", "code": "FPAR", "type": "sale", "default_account_id": compte_ventes.id}
)


# --- Postes de facturation et responsables : des fonctions, jamais des personnes ------------------------------------
groupes = [env.ref("account.group_account_invoice"), env.ref("project.group_project_user")]  # noqa: F821


def utilisateur(nom, login):
    return Users.create(
        {
            "name": nom,
            "login": login,
            "email": f"{login}@example.com",
            "group_ids": [(4, groupe.id) for groupe in groupes],
        }
    )


jour_poste = utilisateur("Accueil jour", "accueil.jour")
soir_poste = utilisateur("Accueil soir", "accueil.soir")
utilisateur("Responsable de l'accueil", "resp.accueil")
utilisateur("Responsable de la facturation", "resp.facturation")
utilisateur("Directrice financière", "direction.financiere")
env["project.project"].create({"name": "Plan d'action — créances"})  # noqa: F821

article = env["product.product"].create(  # noqa: F821
    {"name": "Prestations facturées", "type": "service", "list_price": 100000, "taxes_id": [(5,)]}
)


def client(nom, **values):
    return Partner.create({"name": nom, "is_company": True, "city": "Abidjan", "country_id": ci.id, **values})


ORGANISMES = [
    client(nom)
    for nom in (
        "Mutuelle Horizon Clair", "Assurance Palétuvier", "Mutuelle des Trois Rives", "Prévoyance Harmattan",
        "Assurance Grand Large", "Mutuelle du Fromager",
    )
]  # fmt: skip
ENTREPRISES = [
    client(nom)
    for nom in (
        "Transit de la Baie", "Imprimerie du Phare", "Conserverie Grand Bassin d'Or", "Hôtel des Acajous",
        "Ateliers du Terminal", "Centre d'appels Voix Nette",
    )
]  # fmt: skip
PARTICULIERS = [client(f"Particulier {n:03d}", is_company=False) for n in range(1, 61)]

factures, reglements = [], []


def facture(journal, partenaire, montant, jour, delai, poste, ref=False):
    factures.append(
        {
            "move_type": "out_invoice",
            "journal_id": journal.id,
            "partner_id": partenaire.id,
            "invoice_date": jour,
            "invoice_date_due": jour + timedelta(days=delai),
            "invoice_payment_term_id": False,
            "invoice_user_id": poste.id,
            "ref": ref,
            "invoice_line_ids": [
                (0, 0, {"product_id": article.id, "name": "Prestations", "price_unit": montant, "tax_ids": [(5,)]})
            ],
        }
    )
    return len(factures) - 1


def regle(rang, jour):
    """Le règlement n'existe que s'il est arrivé avant l'arrêté des comptes."""
    if jour <= ARRETE:
        reglements.append((rang, jour))


# --- Organismes : 20 factures par mois, dont 8 par le poste du soir --------------------------------------------------
n = 0
for mois in range(1, 7):
    for i in range(20):
        n += 1
        soir = i % 5 in (1, 3)
        # Numéro manquant : 6 factures sur 8 le soir, 1 sur 12 le jour. Un manque sur trois porte un faux texte.
        manque = i not in (3, 11) if soir else i == 10
        numero = f"PEC-26{mois:02d}-{n:04d}"
        if manque:
            numero = "À COMPLÉTER" if n % 3 == 0 else False
        montant = 250000 + 25000 * ((n * 7) % 13)
        emission = date(2026, mois, 1 + (i * 28) // 20)
        rang = facture(organismes, ORGANISMES[n % 6], montant, emission, 30, soir_poste if soir else jour_poste, numero)
        if manque:
            # L'organisme renvoie la facture : payée 95 à 134 jours après l'émission, une fois le numéro retrouvé.
            regle(rang, emission + timedelta(days=95 + (n * 11) % 40))
        elif n % 23:  # quelques dossiers complets restent en souffrance : la cause n'explique pas tout
            regle(rang, emission + timedelta(days=24 + (n * 5) % 16))

# --- Entreprises : 6 factures par mois -------------------------------------------------------------------------------
for mois in range(1, 7):
    for i in range(6):
        n += 1
        emission = date(2026, mois, 3 + 4 * i)
        montant = 200000 + 50000 * ((n * 5) % 7)
        rang = facture(entreprises, ENTREPRISES[i], montant, emission, 30, jour_poste, f"BC-{n:04d}")
        regle(rang, emission + timedelta(days=28 + (n * 7) % 18))
# Un seul gros litige : visible, mais isolé.
facture(entreprises, ENTREPRISES[4], 3400000, date(2026, 2, 16), 30, jour_poste, "BC-LITIGE-01")
# Une facture réglée, dont le paiement n'a pas été rapproché.
oubliee = facture(entreprises, ENTREPRISES[0], 1250000, date(2026, 3, 12), 30, jour_poste, "BC-0912")

# --- Particuliers : 25 petites factures par mois ---------------------------------------------------------------------
for mois in range(1, 7):
    for i in range(25):
        n += 1
        emission = date(2026, mois, 1 + i)
        montant = 8000 + 2000 * ((n * 3) % 11)
        poste = soir_poste if i % 5 < 2 else jour_poste
        rang = facture(particuliers, PARTICULIERS[(n * 7) % 60], montant, emission, 0, poste)
        if n % 5 not in (0, 2):
            regle(rang, emission + timedelta(days=(n % 4) * 6))

moves = Move.create(factures)
moves.action_post()

reglements.append((oubliee, date(2026, 4, 22)))
paiements = Payment.create(
    [
        {
            "payment_type": "inbound",
            "partner_type": "customer",
            "partner_id": moves[rang].partner_id.id,
            "amount": moves[rang].amount_total,
            "date": jour,
            "memo": moves[rang].name,
            "journal_id": banque.id,
        }
        for rang, jour in reglements
    ]
)
paiements.action_post()
for (rang, _jour), paiement in zip(reglements, paiements, strict=True):
    if rang == oubliee:
        continue
    lignes = (moves[rang].line_ids | paiement.move_id.line_ids).filtered(
        lambda x: x.account_id.account_type == "asset_receivable"
    )
    lignes.reconcile()
env.cr.commit()  # noqa: F821
