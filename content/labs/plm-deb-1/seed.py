# État initial du client, exécuté une fois dans `odoo shell` pour construire la base modèle du lab.
# Toutes les données sont fictives.
ci = env.ref("base.ci")  # noqa: F821
company = env.company  # noqa: F821
company.write(
    {"name": "Ébène & Rotin de Locodjro", "street": "Quai de Locodjro", "city": "Abidjan", "country_id": ci.id}
)
# Opérations et postes de travail visibles pour tous les utilisateurs de l'atelier.
env["res.config.settings"].create({"group_mrp_routings": True}).execute()  # noqa: F821

Product = env["product.product"]  # noqa: F821
Bom = env["mrp.bom"]  # noqa: F821


def article(nom, cout, stock=0):
    produit = Product.create({"name": nom, "type": "consu", "is_storable": True, "standard_price": cout})
    if stock:
        emplacement = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1).lot_stock_id  # noqa: F821
        env["stock.quant"]._update_available_quantity(produit, emplacement, stock)  # noqa: F821
    return produit


plateau = article("Plateau iroko 140 x 70", 38000, 60)
pied_bois = article("Pied en bois", 6000, 300)
article("Pied en métal", 7500, 200)
vis = article("Vis à bois 6 x 60", 50, 5000)
bureau = article("Bureau Lagune", 0)
table = article("Table basse Ébrié", 0)
montage = env["mrp.workcenter"].create({"name": "Montage", "code": "MON", "costs_hour": 6000})  # noqa: F821


def nomenclature(produit, lignes, minutes):
    return Bom.create(
        {
            "product_tmpl_id": produit.product_tmpl_id.id,
            "product_qty": 1,
            "bom_line_ids": [(0, 0, {"product_id": p.id, "product_qty": q}) for p, q in lignes],
            "operation_ids": [
                (0, 0, {"name": "Monter", "workcenter_id": montage.id, "time_mode": "manual",
                        "time_cycle_manual": minutes})
            ],
        }
    )  # fmt: skip


nomenclature(bureau, [(plateau, 1), (pied_bois, 4), (vis, 16)], 45)
nomenclature(table, [(plateau, 1), (pied_bois, 4), (vis, 12)], 30)

env["product.document"].create(  # noqa: F821
    {
        "name": "Plan de montage V1.txt",
        "raw": "Bureau Lagune, version 1 : quatre pieds en bois, seize vis.".encode(),
        "res_model": "product.template",
        "res_id": bureau.product_tmpl_id.id,
        "attached_on_mrp": "bom",
    }
)


def ordre(origine, quantite):
    nouveau = env["mrp.production"].create(  # noqa: F821
        {"product_id": bureau.id, "product_qty": quantite, "origin": origine}
    )
    nouveau.action_confirm()
    return nouveau


# Une commande commencée, une commande confirmée dont les pieds sont déjà découpés.
commencee = ordre("Commande 2041", 12)
commencee.workorder_ids.button_start()
commencee.workorder_ids.button_pending()
ordre("Commande 2042", 6)

# La validation « obligatoire » posée sur la dernière étape : elle est demandée APRÈS l'application.
qualite = env["res.users"].with_context(no_reset_password=True).create(  # noqa: F821
    {
        "name": "Bienvenu Kacou",
        "login": "bienvenu.kacou",
        "group_ids": [(6, 0, [env.ref("base.group_user").id, env.ref("mrp_plm.group_plm_user").id])],  # noqa: F821
    }
)
env["mrp.eco.approval.template"].create(  # noqa: F821
    {
        "name": "Responsable qualité",
        "approval_type": "mandatory",
        "user_ids": [(6, 0, [qualite.id, env.ref("base.user_admin").id])],  # noqa: F821
        "stage_id": env.ref("mrp_plm.ecostage_bom_update_effective").id,  # noqa: F821
    }
)
env.cr.commit()  # noqa: F821
