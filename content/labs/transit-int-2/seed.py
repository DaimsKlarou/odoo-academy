# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives : les montants ne sont ni des tarifs ni des taux de douane réels.
# Erreurs d'octobre : partage à parts égales, TVA d'importation dans le coût, manutention oubliée.
from datetime import datetime

ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {
        "name": "Comptoir du Grès d'Anoumabo",
        "street": "Rue des Carreleurs",
        "city": "Abidjan",
        "country_id": ci.id,
    }
)
if company.chart_template != "ci":
    env["account.chart.template"].try_loading("ci", company=company, install_demo=False)  # noqa: F821

# Une base ivoirienne neuve n'a pas de journal pour les coûts logistiques : sans lui, leur création échoue.
company.lc_journal_id = env["account.journal"].create(  # noqa: F821
    {"name": "Coûts logistiques", "code": "CLOG", "type": "general"}
)

Partner = env["res.partner"]  # noqa: F821
Product = env["product.product"]  # noqa: F821
Picking = env["stock.picking"]  # noqa: F821
Move = env["account.move"]  # noqa: F821
Cost = env["stock.landed.cost"]  # noqa: F821

entrepot = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1)  # noqa: F821
clients = env.ref("stock.stock_location_customers")  # noqa: F821
tva_achat = env["account.tax"].search(  # noqa: F821
    [("type_tax_use", "=", "purchase"), ("amount", "=", 18), ("company_id", "=", company.id), ("name", "=", "18%")],
    limit=1,
)
compte_tva = env["account.account"].search([("code", "=", "445200")], limit=1)  # noqa: F821

importes = env["product.category"].create(  # noqa: F821
    {"name": "Articles importés", "property_cost_method": "average", "property_valuation": "periodic"}
)
gres = Product.create(
    {
        "name": "Grès cérame 60 x 60",
        "type": "consu",
        "is_storable": True,
        "categ_id": importes.id,
        "uom_id": env.ref("uom.product_uom_square_meter").id,  # noqa: F821
        "weight": 20,
        "list_price": 12_500,
    }
)
mitigeur = Product.create(
    {
        "name": "Mitigeur de lavabo",
        "type": "consu",
        "is_storable": True,
        "categ_id": importes.id,
        "weight": 5,
        "list_price": 36_000,
    }
)
fret, droits, manutention, tva_import = Product.create(
    [
        {
            "name": nom,
            "type": "service",
            "sale_ok": False,
            "landed_cost_ok": True,
            "split_method_landed_cost": "equal",
            "supplier_taxes_id": [(6, 0, [])],
        }
        for nom in ("Fret maritime", "Droits de douane", "Manutention au port", "TVA à l'importation")
    ]
)
usine, armateur, douane, quai, chantier = Partner.create(
    [
        {"name": nom, "is_company": True, "city": ville}
        for nom, ville in (
            ("Azulejos del Puerto", "Castellón"),
            ("Compagnie Maritime du Golfe", "Abidjan"),
            ("Bureau de douane (fictif)", "Abidjan"),
            ("Manutention du Quai Sud", "Abidjan"),
            ("Résidence Les Alizés", "Abidjan"),
        )
    ]
)


def dater(transfert, jour):
    moment = datetime.fromisoformat(f"{jour} 10:00:00")
    transfert.move_ids.write({"date": moment})
    transfert.move_ids.move_line_ids.write({"date": moment})
    transfert.write({"date_done": moment, "scheduled_date": moment})


def arrivage(jour, conteneur, lignes):
    commande = env["purchase.order"].create(  # noqa: F821
        {
            "partner_id": usine.id,
            "partner_ref": conteneur,
            "date_order": f"{jour} 08:00:00",
            "order_line": [
                (0, 0, {"product_id": p.id, "product_qty": quantite, "price_unit": prix, "tax_ids": [(6, 0, [])]})
                for p, quantite, prix in lignes
            ],
        }
    )
    commande.button_confirm()
    reception = commande.picking_ids
    reception.button_validate()
    dater(reception, jour)
    reception.origin = f"{commande.name}, conteneur {conteneur}"
    return reception


def facture(partenaire, reference, jour, lignes):
    piece = Move.create(
        {
            "move_type": "in_invoice",
            "partner_id": partenaire.id,
            "ref": reference,
            "invoice_date": jour,
            "date": jour,
            "invoice_line_ids": [(0, 0, ligne) for ligne in lignes],
        }
    )
    piece.action_post()
    return piece


def ligne(article, libelle, montant, taxe=None):
    return {
        "product_id": article.id,
        "name": libelle,
        "price_unit": montant,
        "tax_ids": [(6, 0, taxe.ids if taxe else [])],
        "is_landed_costs_line": False,
    }


def cout(reception, jour, repartition):
    piece = Cost.create(
        {
            "date": jour,
            "picking_ids": [(6, 0, reception.ids)],
            "cost_lines": [
                (
                    0,
                    0,
                    {
                        "product_id": article.id,
                        "name": article.name,
                        "price_unit": montant,
                        "split_method": methode,
                        "account_id": article.product_tmpl_id.get_product_accounts()["expense"].id,
                    },
                )
                for article, montant, methode in repartition
            ],
        }
    )
    piece.button_validate()
    return piece


def factures_arrivage(mois, conteneur, montants):
    """Trois factures de prestataires ; la TVA payée en douane est sur son compte, hors article."""
    m_fret, m_droits, m_tva, m_manutention = montants
    facture(armateur, f"CMG-{mois}-24", f"2026-{mois}-11", [ligne(fret, f"Fret, conteneur {conteneur}", m_fret)])
    facture(
        douane,
        f"LIQ-{mois}-24",
        f"2026-{mois}-12",
        [
            ligne(droits, f"Droits de douane, conteneur {conteneur}", m_droits),
            {
                "name": f"TVA à l'importation, conteneur {conteneur}",
                "account_id": compte_tva.id,
                "price_unit": m_tva,
                "tax_ids": [(6, 0, [])],
            },
        ],
    )
    facture(
        quai,
        f"MQS-{mois}-24",
        f"2026-{mois}-16",
        [ligne(manutention, f"Manutention, conteneur {conteneur}", m_manutention, tva_achat)],
    )


# Septembre : tout est juste.
septembre = arrivage("2026-09-10", "CMGU7701830", [(gres, 400, 5_400), (mitigeur, 100, 20_000)])
factures_arrivage("09", "CMGU7701830", (850_000, 624_000, 1_014_120, 170_000))
cout(
    septembre,
    "2026-09-17",
    [
        (fret, 850_000, "by_weight"),
        (droits, 624_000, "by_current_cost_price"),
        (manutention, 170_000, "by_weight"),
    ],
)

# Octobre : coût validé trop vite, avant la facture de manutention.
octobre = arrivage("2026-10-10", "CMGU7702416", [(gres, 1_200, 5_000), (mitigeur, 200, 20_000)])
factures_arrivage("10", "CMGU7702416", (2_500_000, 1_500_000, 2_520_000, 500_000))
cout(
    octobre,
    "2026-10-13",
    [(fret, 2_500_000, "equal"), (droits, 1_500_000, "equal"), (tva_import, 2_520_000, "equal")],
)

livraison = Picking.create(
    {
        "partner_id": chantier.id,
        "picking_type_id": entrepot.out_type_id.id,
        "location_id": entrepot.lot_stock_id.id,
        "location_dest_id": clients.id,
        "move_ids": [
            (
                0,
                0,
                {
                    "product_id": gres.id,
                    "product_uom_qty": 600,
                    "product_uom": gres.uom_id.id,
                    "location_id": entrepot.lot_stock_id.id,
                    "location_dest_id": clients.id,
                },
            )
        ],
    }
)
livraison.action_confirm()
livraison.action_assign()
livraison.move_ids.quantity = 600
livraison.move_ids.picked = True
livraison.button_validate()
dater(livraison, "2026-10-20")

env.cr.commit()  # noqa: F821
