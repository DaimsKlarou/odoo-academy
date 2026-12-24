"""Bonne correction de transit-int-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""

DOSSIER = "LT-2026-0118"


def _un(odoo, modele, domaine):
    return odoo.search_read(modele, domaine, ["id"], limit=1)[0]["id"]


def solve(odoo):
    dossier = _un(odoo, "x_dossier", [("x_name", "=", DOSSIER)])
    reel = {
        "fret": (3_350_000, "CMG-8841"),
        "droits": (4_260_000, "LIQ-30412"),
        "manutention": (650_000, "MQS-5527 et avoir MQS-A071"),
        "livraison": (310_000, "TDC-1190"),
    }
    for nature, (montant, piece) in reel.items():
        ligne = _un(odoo, "x_frais", [("x_dossier_id", "=", dossier), ("x_nature", "=", nature)])
        odoo.call("x_frais", "write", ids=[ligne], vals={"x_montant_reel": montant, "x_piece": piece})
    odoo.call(
        "x_frais",
        "create",
        vals_list=[
            {
                "x_dossier_id": dossier,
                "x_nature": "surestaries",
                "x_name": "Surestaries, à notre charge",
                "x_prestataire_id": _un(odoo, "res.partner", [("name", "=", "Compagnie Maritime du Golfe")]),
                "x_montant_reel": 240_000,
                "x_piece": "CMG-9013",
            }
        ],
    )

    debours = _un(odoo, "product.product", [("name", "=", "Débours")])
    honoraires = _un(odoo, "product.product", [("name", "=", "Honoraires de transit")])
    lignes = [
        [0, 0, {"product_id": debours, "name": f"Débours, pièce {piece}", "price_unit": montant}]
        for montant, piece in reel.values()
    ]
    lignes.append([0, 0, {"product_id": honoraires, "price_unit": 450_000}])
    facture = odoo.call(
        "account.move",
        "create",
        vals_list=[
            {
                "move_type": "out_invoice",
                "partner_id": _un(odoo, "res.partner", [("name", "=", "Comptoir Ménager de Tiébissou")]),
                "invoice_date": "2026-10-30",
                "ref": DOSSIER,
                "invoice_line_ids": lignes,
            }
        ],
    )
    odoo.call("account.move", "action_post", ids=facture)

    odoo.call(
        "x_document",
        "create",
        vals_list=[
            {
                "x_dossier_id": dossier,
                "x_type": "autre",
                "x_name": "Réclamation à Assurances du Quai Nord",
                "x_etat": "attendu",
                "x_remarque": "Montant réclamé : 1 500 000 FCFA",
            }
        ],
    )
    conteneur = _un(odoo, "x_conteneur", [("x_dossier_id", "=", dossier)])
    odoo.call("x_conteneur", "write", ids=[conteneur], vals={"x_date_retour": "2026-10-22"})
    odoo.call("x_dossier", "write", ids=[dossier], vals={"x_date_livraison": "2026-10-14", "x_etat": "clos"})
    odoo.call(
        "x_dossier",
        "message_post",
        ids=[dossier],
        message_type="comment",
        body="Dossier clos. Estimé 8 230 000 FCFA, réel 8 810 000 FCFA : écart de 580 000 FCFA, dont 240 000 de "
        "surestaries à notre charge. Réclamation envoyée à l'assureur : 1 500 000 FCFA.",
    )
