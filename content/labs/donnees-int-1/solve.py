"""Bonne correction de donnees-int-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

`FILES` : fichiers que l'apprenant écrit dans l'espace de code (chemin → contenu).
"""

from pathlib import Path

DEPART = Path(__file__).parent / "starter/analyse_ventes"

REQUETE = '''\
        """Une ligne par ligne de facture ou d'avoir comptabilisé, doublons de reprise écartés."""
        return SQL(
            """
            WITH pieces AS (
                SELECT move.id, move.move_type, move.invoice_date, move.partner_id, move.company_id,
                       move.invoice_currency_rate AS taux,
                       CASE WHEN move.move_type = 'out_refund' THEN -1 ELSE 1 END AS signe,
                       CASE WHEN COALESCE(TRIM(move.ref), '') = '' THEN 1
                            ELSE row_number() OVER (
                                PARTITION BY move.company_id, move.move_type, move.commercial_partner_id, move.ref,
                                             move.invoice_date, move.currency_id, move.amount_total
                                ORDER BY move.id)
                       END AS rang
                  FROM account_move move
                 WHERE move.move_type IN ('out_invoice', 'out_refund')
                   AND move.state = 'posted'
            )
            SELECT line.id AS id,
                   piece.id AS facture_id,
                   piece.invoice_date AS date_facture,
                   piece.partner_id AS client_id,
                   line.product_id AS product_id,
                   template.categ_id AS categ_id,
                   piece.company_id AS company_id,
                   company.currency_id AS currency_id,
                   piece.signe * line.quantity * COALESCE(uom.factor, 1) / COALESCE(reference.factor, 1) AS quantite,
                   piece.signe * line.quantity * line.price_unit / COALESCE(NULLIF(piece.taux, 0), 1) AS montant_brut,
                   piece.signe * line.quantity * line.price_unit / COALESCE(NULLIF(piece.taux, 0), 1)
                       + line.balance AS remise,
                   -line.balance AS montant_net
              FROM account_move_line line
              JOIN pieces piece ON piece.id = line.move_id AND piece.rang = 1
              JOIN res_company company ON company.id = piece.company_id
              LEFT JOIN product_product product ON product.id = line.product_id
              LEFT JOIN product_template template ON template.id = product.product_tmpl_id
              LEFT JOIN uom_uom uom ON uom.id = line.product_uom_id
              LEFT JOIN uom_uom reference ON reference.id = template.uom_id
             WHERE line.display_type = 'product'
            """
        )
'''

CONTENU = """\
        self.ensure_one()
        groupes = self.env["analyse.vente"]._read_group(
            [("date_facture", ">=", self.date_debut), ("date_facture", "<=", self.date_fin)],
            ["date_facture:month", "categ_id"],
            ["quantite:sum", "montant_brut:sum", "remise:sum", "montant_net:sum"],
        )
        tampon = io.StringIO()
        sortie = csv.writer(tampon, delimiter=";", lineterminator="\\n")
        sortie.writerow(ENTETE)
        for mois, famille, quantite, brut, remise, net in groupes:
            sortie.writerow(
                [mois.strftime("%Y-%m"), famille.name or "Sans famille", round(quantite, 2)]
                + [round(montant) for montant in (brut, remise, net)]
            )
        return tampon.getvalue()
"""


def _rapport():
    code = (DEPART / "models/rapport.py").read_text(encoding="utf-8")
    code = code[: code.index('        """Première version')] + REQUETE
    return (
        code.replace(
            '["state", "move_type", "invoice_date", "partner_id", "ref"]',
            '["state", "move_type", "invoice_date", "partner_id", "ref", "amount_total", "invoice_currency_rate"]',
        )
        .replace('"price_subtotal", "display_type"]', '"balance", "display_type"]')
        .replace('"product.template": ["categ_id"],', '"product.template": ["categ_id", "uom_id"],')
    )


def _export():
    code = (DEPART / "models/export.py").read_text(encoding="utf-8")
    code = code[: code.rindex("        self.ensure_one()")] + CONTENU
    return code.replace("import base64\n", "import base64\nimport csv\nimport io\n", 1)


FILES = {
    "analyse_ventes/models/rapport.py": _rapport(),
    "analyse_ventes/models/export.py": _export(),
}
