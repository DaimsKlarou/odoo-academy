from odoo import http  # noqa: F401  (http.Controller et http.route)
from odoo.http import request  # noqa: F401  (le corps brut, les en-têtes et l'environnement Odoo)


class WebhookPaiement(http.Controller):
    # À écrire : la route POST /webhook/paiement décrite dans le ticket.
    #
    # Pistes :
    # - request.httprequest.get_data() donne le corps brut, exactement ce que le prestataire a signé ;
    # - request.httprequest.headers.get("X-Signature") donne la signature reçue ;
    # - le secret se lit avec request.env["ir.config_parameter"].sudo().get_param("academy.webhook_secret") ;
    # - request.make_json_response(données, status=401) fabrique une réponse JSON avec un code HTTP ;
    # - le modèle academy.paiement a deux champs : reference et montant.
    pass
