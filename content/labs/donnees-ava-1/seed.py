# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives et calculées, donc toujours identiques. Pièges voulus : voir check.py.
from datetime import date, datetime

ref = env.ref  # noqa: F821
xof, gnf = ref("base.XOF"), ref("base.GNF")
gnf.active = True
abidjan = env.company  # noqa: F821
abidjan.write({"name": "Comoé Négoce Abidjan", "city": "Abidjan", "country_id": ref("base.ci").id})
# Le contexte évite l'installation automatique d'une localisation par pays : le plan est chargé juste après.
Company = env["res.company"].with_context(chart_template_load=True)  # noqa: F821
bouake = Company.create({"name": "Comoé Négoce Bouaké", "city": "Bouaké", "country_id": ref("base.ci").id})
conakry = Company.create({"name": "Comoé Négoce Conakry", "city": "Conakry", "country_id": ref("base.gn").id})
bouake, conakry = bouake.with_env(env), conakry.with_env(env)  # noqa: F821
SOCIETES = abidjan | bouake | conakry
env.user.company_ids = SOCIETES  # noqa: F821
ref("base.user_admin").company_ids = SOCIETES
# Les trois sociétés suivent le même plan SYSCOHADA ; Conakry tient ses comptes en francs guinéens.
for societe in SOCIETES:
    if societe.chart_template != "ci":
        env["account.chart.template"].try_loading("ci", company=societe, install_demo=False)  # noqa: F821
conakry.currency_id = gnf
# Odoo ne crée d'entrepôt que pour la première société.
env["stock.warehouse"].create(  # noqa: F821
    [{"name": societe.name, "code": societe.city[:3].upper(), "company_id": societe.id} for societe in bouake | conakry]
)
assert conakry.currency_id == gnf and bouake.currency_id == xof, "monnaies des sociétés"
# Le plan SYSCOHADA ne désigne pas de compte de stock : on le règle dans chaque société.
for societe in SOCIETES:
    comptes = env["account.account"].with_company(societe).with_context(allowed_company_ids=societe.ids)  # noqa: F821
    marchandises = comptes.search([("code", "=like", "3111%"), ("company_ids", "in", societe.ids)], limit=1)
    marchandises.account_stock_variation_id = comptes.search(
        [("code", "=like", "6031%"), ("company_ids", "in", societe.ids)], limit=1
    )
    societe.account_stock_valuation_id = marchandises
# Francs guinéens pour un franc CFA : le taux change chaque mois en fin d'année.
env["res.currency.rate"].search([("currency_id", "=", gnf.id)]).unlink()  # noqa: F821
for jour, taux in ((date(2026, 1, 1), 14.0), (date(2026, 11, 1), 15.0), (date(2026, 12, 1), 16.0)):
    env["res.currency.rate"].create({"currency_id": gnf.id, "name": jour, "rate": taux, "company_id": False})  # noqa: F821

env["res.users"].with_context(no_reset_password=True).create(  # noqa: F821
    {
        "name": "Mariam Sylla",
        "login": "mariam.conakry",
        "company_id": conakry.id,
        "company_ids": [(6, 0, conakry.ids)],
        "group_ids": [(6, 0, [ref("base.group_user").id, ref("account.group_account_invoice").id])],
    }
)

clients = env["res.partner"].create(  # noqa: F821
    [
        {"name": f"{genre} {lieu}", "is_company": True, "customer_rank": 1}
        for genre in ("Établissements", "Dépôt", "Marché")
        for lieu in ("du Centre", "de la Gare", "du Fleuve", "des Collines")
    ]
)
NOMS = ["Riz 25 kg", "Huile 20 L", "Sucre 50 kg", "Farine 50 kg", "Lait en poudre", "Tomate concentrée", "Savon",
        "Sardines", "Pâtes", "Sel", "Café soluble", "Eau 1,5 L"]  # fmt: skip
articles = env["product.product"].create(  # noqa: F821
    [
        {"name": nom, "default_code": f"CN-{rang + 1:02d}", "type": "consu", "is_storable": True, "list_price": 20000}
        for rang, nom in enumerate(NOMS)
    ]
)


def contexte(societe):
    """Environnement limité à une seule société."""
    return env(context={"allowed_company_ids": societe.ids, "tracking_disable": True})  # noqa: F821


def ecriture(e, journal, jour, libelle, lignes):
    piece = e["account.move"].create(
        {
            "move_type": "entry",
            "journal_id": journal.id,
            "date": jour,
            "ref": libelle,
            "line_ids": [(0, 0, {"account_id": c.id, "name": libelle, "debit": d, "credit": k}) for c, d, k in lignes],
        }
    )
    piece.action_post()
    return piece


def ventes(societe, graine, echelle):
    """Cinq factures par mois ; environ une sur trois reste impayée, certaines sont payées bien plus tard."""
    e = contexte(societe)
    banque = e["account.journal"].search([("type", "=", "bank"), ("company_id", "=", societe.id)], limit=1)
    attente = e["account.account"].create(
        {"code": "521900", "name": "Encaissements en attente", "account_type": "asset_current", "reconcile": True}
    )
    banque.inbound_payment_method_line_ids.payment_account_id = attente
    for mois in range(1, 13):
        for k in range(5):
            rang = mois * 5 + k + graine
            jour = date(2026, mois, 2 + rang * 3 % (18 if mois == 12 else 26))
            facture = e["account.move"].create(
                {
                    "move_type": "out_refund" if rang % 17 == 3 else "out_invoice",
                    "partner_id": clients[rang % len(clients)].id,
                    "invoice_date": jour,
                    "invoice_line_ids": [
                        (
                            0,
                            0,
                            {
                                "product_id": articles[rang % len(articles)].id,
                                "quantity": 10 + rang % 23,
                                "price_unit": (15000 + 1000 * (rang % 9)) * echelle,
                                "tax_ids": [(5, 0, 0)],
                            },
                        )
                    ],
                }
            )
            facture.action_post()
            if rang % 3 == 0 or facture.move_type == "out_refund":
                continue
            # Payée 20 ou 45 jours après, en entier ou à moitié ; jamais après le 15 décembre.
            reglement = date.fromordinal(jour.toordinal() + (20 if rang % 2 else 45))
            if reglement > date(2026, 12, 15):
                continue
            montant = facture.amount_total if rang % 5 else facture.amount_total // 2
            e["account.payment.register"].with_context(active_model="account.move", active_ids=facture.ids).create(
                {"journal_id": banque.id, "amount": montant, "payment_date": reglement}
            ).action_create_payments()
    return e, banque


Valeur = {"valuation_date": datetime(2026, 1, 1)}


def stock(societe, graine, echelle):
    """Entrée en janvier, une sortie par mois, coût révisé le 10 novembre puis le 5 décembre pour quatre articles."""
    e = contexte(societe)
    entrepot = e["stock.warehouse"].search([("company_id", "=", societe.id)], limit=1)
    magasin = entrepot.lot_stock_id
    fournisseurs, sortie = ref("stock.stock_location_suppliers"), ref("stock.stock_location_customers")
    produits = e["product.product"].browse(articles.ids)
    for rang, produit in enumerate(produits):
        produit.with_context(**Valeur).standard_price = (9000 + 700 * rang) * echelle
    mouvements = []
    for rang, produit in enumerate(produits):
        lots = [(datetime(2026, 1, 5, 9), 500 + 10 * rang + graine, fournisseurs, magasin)]
        lots += [(datetime(2026, m, 20, 9), 12 + (rang + m + graine) % 20, magasin, sortie) for m in range(2, 13)]
        mouvements += [(produit, *lot) for lot in lots]
    for produit, jour, quantite, origine, destination in mouvements:
        mouvement = e["stock.move"].create(
            {
                "product_id": produit.id,
                "product_uom_qty": quantite,
                "product_uom": produit.uom_id.id,
                "location_id": origine.id,
                "location_dest_id": destination.id,
                "company_id": societe.id,
                "origin": "Reprise 2026",
            }
        )
        mouvement._action_confirm()
        mouvement.quantity = quantite
        mouvement.picked = True
        mouvement._action_done()
        mouvement.move_line_ids.date = jour
        mouvement.date = jour
    for jour, facteur in ((datetime(2026, 11, 10, 8), 1.1), (datetime(2026, 12, 5, 8), 1.2)):
        for produit in produits[graine % 3 :: 3]:
            produit.with_context(valuation_date=jour).standard_price = round(produit.standard_price * facteur)
    env.flush_all()  # noqa: F821
    return e, produits


def valeur_stock(e, produits, jour):
    return sum(produits.with_context(to_date=jour).mapped("total_value"))


for societe, graine, echelle in ((abidjan, 0, 1), (bouake, 7, 1), (conakry, 11, 14)):
    e, banque = ventes(societe, graine, echelle)
    e, produits = stock(societe, graine, echelle)
    divers = e["account.journal"].search([("type", "=", "general"), ("company_id", "=", societe.id)], limit=1)
    compte_stock = e.company.account_stock_valuation_id
    variation = compte_stock.account_stock_variation_id
    solde = 0
    for jour in (date(2026, 9, 30), date(2026, 10, 31), date(2026, 11, 30)):
        # Piège : la comptable de Bouaké a oublié la variation de stock de novembre.
        if societe == bouake and jour.month == 11:
            continue
        valeur = valeur_stock(e, produits, jour)
        delta, solde = valeur - solde, valeur
        ecriture(
            e,
            divers,
            jour,
            "Variation de stock",
            [(compte_stock, max(delta, 0), max(-delta, 0)), (variation, max(-delta, 0), max(delta, 0))],
        )
    if societe == abidjan:
        # Piège : une avance reçue d'un client, pas encore imputée sur une facture.
        e["account.payment"].create(
            {
                "payment_type": "inbound",
                "partner_type": "customer",
                "partner_id": clients[3].id,
                "amount": 2500000,
                "date": date(2026, 10, 20),
                "journal_id": banque.id,
            }
        ).action_post()
    if societe == conakry:
        # Piège : une écriture saisie à la main sur le compte clients, sans facture.
        collectif = e["account.account"].search(
            [("account_type", "=", "asset_receivable"), ("company_ids", "in", societe.ids)], order="code", limit=1
        )
        produit_divers = e["account.account"].search(
            [("account_type", "=", "income"), ("company_ids", "in", societe.ids)], order="code", limit=1
        )
        ecriture(
            e,
            divers,
            date(2026, 11, 15),
            "Régularisation à justifier",
            [(collectif, 8000000, 0), (produit_divers, 0, 8000000)],
        )
env.cr.commit()  # noqa: F821
