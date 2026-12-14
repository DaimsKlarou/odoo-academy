from odoo import fields, models  # noqa: F401  (fields servira à déclarer les champs)


class Visite(models.Model):
    _name = "academy.visite"
    _description = "Visite client"

    # À écrire : les champs demandés par le ticket (objet, client, date, commercial, note).
    # Pensez aux champs obligatoires et aux valeurs par défaut (la date du jour, l'utilisateur connecté).
