"""Bonne correction de controleurs-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

`FILES` : fichiers que l'apprenant écrit dans l'espace de code (chemin → contenu).
"""

WEBHOOK = '''\
import hashlib
import hmac
import json

from odoo import http
from odoo.http import request


class WebhookPaiement(http.Controller):
    @http.route("/webhook/paiement", type="http", auth="public", methods=["POST"], csrf=False)
    def paiement(self, **kwargs):
        corps = request.httprequest.get_data()
        secret = request.env["ir.config_parameter"].sudo().get_param("academy.webhook_secret", "")
        recu = request.httprequest.headers.get("X-Signature", "")
        attendu = hmac.new(secret.encode(), corps, hashlib.sha256).hexdigest()
        if not secret or not hmac.compare_digest(attendu, recu):
            return request.make_json_response({"status": "signature invalide"}, status=401)

        try:
            donnees = json.loads(corps)
            reference = str(donnees["reference"])
            montant = float(donnees["montant"])
        except (ValueError, KeyError, TypeError):
            return request.make_json_response({"status": "requête invalide"}, status=400)

        paiements = request.env["academy.paiement"].sudo()
        if paiements.search_count([("reference", "=", reference)]):
            return request.make_json_response({"status": "déjà reçu"}, status=200)
        paiements.create({"reference": reference, "montant": montant})
        return request.make_json_response({"status": "ok"}, status=200)
'''

FILES = {"academy_webhook/controllers/webhook.py": WEBHOOK}
