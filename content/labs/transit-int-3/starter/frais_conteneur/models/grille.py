from odoo import fields, models

TYPES = [("20", "20 pieds"), ("40", "40 pieds")]


class FraisGrille(models.Model):
    """Les tarifs d'une compagnie, à partir d'une date. Fourni : rien à changer ici."""

    _name = "frais.grille"
    _description = "Grille de frais"
    _order = "compagnie_id, type_conteneur, nature, date_debut desc"

    name = fields.Char("Grille", required=True)
    compagnie_id = fields.Many2one("res.partner", "Compagnie", required=True, ondelete="restrict")
    type_conteneur = fields.Selection(TYPES, "Type de conteneur", required=True)
    nature = fields.Selection(
        [("surestaries", "Surestaries (au port)"), ("detention", "Détention (hors du port)")], "Frais", required=True
    )
    date_debut = fields.Date("En vigueur à partir du", required=True)
    jours_franchise = fields.Integer("Jours de franchise")
    palier_ids = fields.One2many("frais.palier", "grille_id", "Paliers")

    _grille_unique = models.Constraint(
        "UNIQUE(compagnie_id, type_conteneur, nature, date_debut)",
        "Cette compagnie a déjà une grille pour ce type, ce frais et cette date.",
    )


class FraisPalier(models.Model):
    _name = "frais.palier"
    _description = "Palier de frais"

    grille_id = fields.Many2one("frais.grille", "Grille", required=True, index=True, ondelete="cascade")
    a_partir_de = fields.Integer("À partir du jour facturé", required=True, default=1)
    tarif_jour = fields.Float("Tarif par jour", required=True)
