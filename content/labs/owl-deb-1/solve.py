"""Bonne correction de owl-deb-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

`FILES` : fichiers que l'apprenant écrit dans l'espace de code (chemin → contenu).
`BROKEN` : sabotage de la preuve (une erreur dans un fichier de données, que l'installation refuse).
"""

MANIFEST = """\
{
    "name": "Compteur de colis",
    "version": "19.0.1.0.0",
    "summary": "Un compteur de colis pour les quais de réception",
    "author": "Distri-Plus Yopougon",
    "depends": ["web"],
    "data": ["views/actions.xml"],
    "assets": {
        "web.assets_backend": [
            "academy_owl/static/src/**/*",
        ],
    },
    "license": "LGPL-3",
    "installable": True,
}
"""

COMPTEUR_JS = """\
import { Component, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";

export class Compteur extends Component {
    static template = "academy_owl.Compteur";

    setup() {
        this.state = useState({ valeur: 0 });
    }

    incrementer() {
        this.state.valeur++;
    }
}

registry.category("actions").add("academy_owl.compteur", Compteur);
"""

COMPTEUR_XML = """\
<?xml version="1.0" encoding="UTF-8"?>
<templates xml:space="preserve">
    <t t-name="academy_owl.Compteur">
        <div class="p-4">
            <h2>Compteur de colis</h2>
            <p class="fs-1">Colis comptés : <span class="o_compteur_valeur" t-out="state.valeur"/></p>
            <button class="btn btn-primary btn-lg" t-on-click="incrementer">+1</button>
        </div>
    </t>
</templates>
"""

FILES = {
    "academy_owl/__manifest__.py": MANIFEST,
    "academy_owl/static/src/compteur.js": COMPTEUR_JS,
    "academy_owl/static/src/compteur.xml": COMPTEUR_XML,
}

BROKEN = {"academy_owl/views/actions.xml": "<odoo>\n    <record id=\"casse\" model=\"ir.actions.client\">\n</odoo>\n"}
