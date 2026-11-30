"""État initial : trois candidatures reçues par e-mail, sans poste. Toutes les données sont fictives."""


def seed(odoo):
    odoo.call(
        "hr.applicant",
        "create",
        vals_list=[
            {"partner_name": "Aïcha Soro", "email_from": "aicha.soro@example.test", "partner_phone": "+225 07 00 00 01 01"},
            {"partner_name": "Kévin Brou", "email_from": "kevin.brou@example.test", "partner_phone": "+225 07 00 00 02 02"},
            {"partner_name": "Mariam Cissé", "email_from": "mariam.cisse@example.test", "partner_phone": "+225 07 00 00 03 03"},
        ],
    )
