"""Bonne correction de analyse-ava-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

La vraie cause : en avril, les achats remplacent la mangue Kent calibrée (260 FCFA/kg) par de la mangue tout-venant
(212 FCFA/kg, soit 18 % de moins). L'atelier en consomme 2,5 kg par bouteille au lieu de 1,5 kg. Le fruit passe donc de
390 à 530 FCFA par bouteille : l'« économie » des achats coûte 140 FCFA par bouteille.
Le groupe témoin : au T2, un ordre de mangue sur quatre utilise encore la mangue Kent, sur la même ligne. Il reste à
565 FCFA de composants par bouteille (390 + bouteille 145 + sucre 30), contre 705 pour les autres.
Surcoût du T2 : 140 FCFA x 45 000 bouteilles = 6 300 000 FCFA.

Marges (commandes confirmées, coûts corrigés) : T1 54 546 300, T2 46 306 440, soit -8 239 860 FCFA, dont 6 600 000 sur
le jus de mangue (80 %).
Pièges voulus : trois coûts à zéro en février (marge T1 gonflée de 1 568 000), deux devis et une commande annulée, le
filtre « 365 derniers jours » de l'analyse des ventes, les remises (+886 860 FCFA : réel, mais mineur), la bouteille
(+5 FCFA), la ligne qui vieillit (écartée par les ordres Kent du T2), la moyenne non pondérée du coût par unité.
"""

CHIFFRES = {
    "Marge brute T1 2026": "54 546 300 FCFA",
    "Marge brute T2 2026": "46 306 440 FCFA",
    "Taux de marge T1 2026": "41,4 %",
    "Taux de marge T2 2026": "35,5 %",
    "Remises T1 2026": "713 700 FCFA",
    "Remises T2 2026": "1 600 560 FCFA",
    "Article le plus touché": "Jus de mangue 1 L",
    "Baisse de marge de cet article": "6 600 000 FCFA",
    "Coût matière normal par bouteille": "565 FCFA",
    "Coût matière anormal par bouteille": "705 FCFA",
    "Surcoût du T2 2026": "6 300 000 FCFA",
    "Cause retenue": "la mangue tout-venant, moins chère au kilo, demande 2,5 kg par bouteille au lieu de 1,5 kg.",
}
TEXTES = {
    "Résumé": "La marge perd 8,2 millions de FCFA au T2 2026. Le jus de mangue en explique 80 %. La nouvelle mangue "
    "coûte moins cher au kilo, mais il en faut bien plus. Nous proposons de revenir à la mangue calibrée.",
    "Question": "Pourquoi la marge du T2 2026 est-elle inférieure à celle du T1, et que décider avant août ?",
    "Données et limites": "Commandes confirmées, hors devis et commandes annulées. Trois coûts à zéro ont été corrigés "
    "en février. Les livraisons ne sont pas suivies dans Odoo.",
    "Causes": "Au T2, les ordres faits avec la mangue Kent gardent 1,5 kg par bouteille sur la même ligne : la ligne "
    "n'est pas en cause. Les remises augmentent de 886 860 FCFA seulement, soit 11 % de la baisse.",
    "Conséquences": "Le surcoût atteint 6 300 000 FCFA sur le trimestre, pour 45 000 bouteilles concernées.",
    "Recommandations": "Revenir à la mangue Kent calibrée. Responsable : responsable des achats. Échéance : 31/07/2026."
    " Indicateur : 1,5 kg de fruit par bouteille.",
}


def corriger_couts(odoo):
    lignes = odoo.search_read(
        "sale.order.line", [("order_id.state", "=", "sale"), ("purchase_price", "=", 0)], ["id"]
    )
    odoo.call("sale.order.line", "write", ids=[x["id"] for x in lignes], vals={"purchase_price": 560})


def rapport(odoo, chiffres=None, textes=None, titre="Rapport d'analyse : marge du 2e trimestre 2026"):
    chiffres, textes = {**CHIFFRES, **(chiffres or {})}, {**TEXTES, **(textes or {})}
    corps = ""
    for nom in ("Résumé", "Question", "Données et limites", "Constats", "Causes", "Conséquences", "Recommandations"):
        corps += f"<h2>{nom}</h2>"
        if nom == "Constats":
            corps += "<ul>" + "".join(f"<li>{k} : {v}</li>" for k, v in chiffres.items()) + "</ul>"
        else:
            corps += f"<p>{textes[nom]}</p>"
    odoo.call("knowledge.article", "create", vals_list=[{"name": titre, "body": corps}])


def solve(odoo):
    corriger_couts(odoo)
    rapport(odoo)
