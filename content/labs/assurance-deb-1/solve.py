"""Bonne correction de assurance-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""

REPONSES = {
    "POL-AUTO-0412": ("OUI", "prime payée, garantie Bris de glace", "25 000 FCFA à sa charge (franchise)"),
    "POL-SAN-0977": ("NON", "prime de la période non soldée", "260 000 FCFA à verser"),
    "POL-SAN-1043": ("NON", "délai de carence de 90 jours en optique", "couverte à partir du 30/01/2027"),
}


def noter(odoo, numero, lignes):
    [police] = odoo.search_read("x_police", [("x_name", "=", numero)], ["id"])
    odoo.call(
        "x_police",
        "message_post",
        ids=[police["id"]],
        body="\n".join(lignes),
        message_type="comment",
        subtype_xmlid="mail.mt_note",
    )


def solve(odoo):
    for numero, (reponse, motif, retenir) in REPONSES.items():
        noter(odoo, numero, [f"Réponse : {reponse}", f"Motif : {motif}", f"À retenir : {retenir}"])
