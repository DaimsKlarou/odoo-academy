"""État initial : une fiche vide (Salif Koffi) à compléter. Le reste vient du profil « rh ». Données fictives."""


def seed(odoo):
    odoo.call("hr.employee", "create", vals_list=[{"name": "Salif Koffi", "tz": "Africa/Abidjan"}])
