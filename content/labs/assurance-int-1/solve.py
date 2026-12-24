"""Bonne correction d'assurance-int-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""

DROITS = {
    "SIN-2026-0311": (
        "Hospitalisation",
        420_000,
        "900 000 - 350 000 (régime de base) = 550 000 ; - 25 000 (franchise) = 525 000 ; x 80 % = 420 000 FCFA. "
        "Reste à charge : 900 000 - 350 000 - 420 000 = 130 000 FCFA.",
    ),
    "SIN-2026-0318": (
        "Hospitalisation",
        350_000,
        "800 000 - 25 000 = 775 000 ; x 80 % = 620 000. Plafond 1 500 000, déjà consommé 1 150 000 en 2026 : "
        "indemnité 350 000 FCFA. Reste à charge : 450 000 FCFA.",
    ),
    "SIN-2026-0325": (
        "Dégât des eaux",
        2_900_000,
        "4 000 000 x 15 000 000 / 20 000 000 = 3 000 000 ; - 100 000 (franchise) = 2 900 000 FCFA. "
        "Reste à charge : 1 100 000 FCFA.",
    ),
}


def solve(odoo):
    for numero, (garantie, indemnite, note) in DROITS.items():
        [sinistre] = odoo.search_read("x_sinistre", [("x_name", "=", numero)], ["id"])
        [ligne] = odoo.search_read("x_garantie", [("x_name", "=", garantie)], ["id"])
        odoo.call(
            "x_sinistre",
            "write",
            ids=[sinistre["id"]],
            vals={"x_garantie_id": ligne["id"], "x_indemnite": indemnite, "x_etat": "accepte"},
        )
        odoo.call("x_sinistre", "message_post", ids=[sinistre["id"]], body=note, message_type="comment")
