from datetime import datetime, time, timedelta

from odoo import Command, api, fields, models


class PlanCharge(models.Model):
    _name = "plan.charge"
    _description = "Plan de charge"
    _order = "date_debut desc, id desc"

    name = fields.Char("Nom", required=True)
    date_debut = fields.Date("Du", required=True)
    date_fin = fields.Date("Au", required=True)
    company_id = fields.Many2one("res.company", "Société", required=True, default=lambda self: self.env.company)
    ligne_ids = fields.One2many("plan.charge.ligne", "plan_id", "Charge par poste et par semaine")

    def _lundis(self):
        """Les lundis des semaines touchées par la période du plan."""
        self.ensure_one()
        lundi = self.date_debut - timedelta(days=self.date_debut.weekday())
        lundis = []
        while lundi <= self.date_fin:
            lundis.append(lundi)
            lundi += timedelta(days=7)
        return lundis

    def action_calculer(self):
        """Refait les lignes du plan. Fourni : vous n'avez normalement rien à changer ici."""
        for plan in self:
            postes = self.env["mrp.workcenter"].search([("company_id", "in", [False, plan.company_id.id])])
            commandes = [Command.clear()]
            for lundi in plan._lundis():
                debut = datetime.combine(lundi, time.min)
                fin = debut + timedelta(days=7)
                necessaires = plan._heures_necessaires(postes, debut, fin)
                disponibles = plan._heures_disponibles(postes, debut, fin)
                commandes += [
                    Command.create(
                        {
                            "workcenter_id": poste.id,
                            "semaine": lundi,
                            "heures_necessaires": necessaires.get(poste.id, 0.0),
                            "heures_disponibles": disponibles.get(poste.id, 0.0),
                        }
                    )
                    for poste in postes
                ]
            plan.ligne_ids = commandes
        return True

    def _heures_necessaires(self, postes, debut, fin):
        """Heures prévues par poste : {id du poste: heures}, de `debut` (compris) à `fin` (non compris).

        Modèle utile : mrp.workorder (workcenter_id, state, production_date, duration_expected en MINUTES).
        """
        # À écrire.
        return {}

    def _heures_disponibles(self, postes, debut, fin):
        """Heures ouvertes par poste : {id du poste: heures}, arrêts de la machine et de l'atelier déduits.

        Pistes : le calendrier du poste (resource_calendar_id), sa ressource (resource_id) et ses absences.
        """
        # À écrire.
        return {}


class PlanChargeLigne(models.Model):
    _name = "plan.charge.ligne"
    _description = "Charge d'un poste pour une semaine"
    _order = "semaine, workcenter_id"

    plan_id = fields.Many2one("plan.charge", "Plan", required=True, index=True, ondelete="cascade")
    workcenter_id = fields.Many2one("mrp.workcenter", "Poste de travail", required=True, ondelete="cascade")
    semaine = fields.Date("Semaine du", required=True)
    heures_necessaires = fields.Float("Heures nécessaires")
    heures_disponibles = fields.Float("Heures disponibles")
    taux_charge = fields.Float("Charge (%)", compute="_compute_charge")
    depassement = fields.Boolean("Dépassement", compute="_compute_charge")

    @api.depends("heures_necessaires", "heures_disponibles")
    def _compute_charge(self):
        """Taux de charge en %, et dépassement du plafond du poste."""
        for ligne in self:
            # À écrire. Pensez au poste fermé toute la semaine (zéro heure disponible).
            ligne.taux_charge = 0.0
            ligne.depassement = False
