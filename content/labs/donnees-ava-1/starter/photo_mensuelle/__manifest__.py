{
    "name": "Photo mensuelle des mesures",
    "version": "19.0.1.0.0",
    "summary": "Créances et stock de chaque société, à une date, rapprochés de la comptabilité",
    "author": "Groupe Comoé Négoce",
    "depends": ["account", "stock_account"],
    "data": [
        "security/ir.model.access.csv",
        "security/photo_rules.xml",
        "views/photo_views.xml",
        "data/ir_cron.xml",
    ],
    "license": "LGPL-3",
    "installable": True,
}
