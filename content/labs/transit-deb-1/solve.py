"""Bonne correction de transit-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant)."""

REPONSES = {
    "IMP-2026-044": ("NON", "le conteneur est encore en mer", "arrivée prévue le 22/12/2026"),
    "IMP-2026-046": ("NON", "pas de bon à enlever, un document est refusé", "le RFCV, à corriger (nombre de colis)"),
    "IMP-2026-043": ("OUI", "déchargé le 08/12, 10 jours de franchise", "dernier jour gratuit le 18/12/2026"),
}


def noter(odoo, numero, lignes):
    [dossier] = odoo.search_read("x_dossier", [("x_name", "=", numero)], ["id"])
    odoo.call(
        "x_dossier",
        "message_post",
        ids=[dossier["id"]],
        body="\n".join(lignes),
        message_type="comment",
        subtype_xmlid="mail.mt_note",
    )


def solve(odoo):
    for numero, (reponse, motif, retenir) in REPONSES.items():
        noter(odoo, numero, [f"Réponse : {reponse}", f"Motif : {motif}", f"À retenir : {retenir}"])
