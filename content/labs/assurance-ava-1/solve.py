"""Bonne correction de assurance-ava-1 (utilisée par scripts/prove_lab.py, jamais montrée à l'apprenant).

`FILES` : fichiers que l'apprenant écrit dans l'espace de code (chemin → contenu).
"""

from pathlib import Path

DEPART = Path(__file__).parent / "starter/primes_recurrentes"

ACCES = """\
id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink
access_prime_contrat,prime.contrat,model_prime_contrat,base.group_user,1,1,1,1
access_prime_echeance,prime.echeance,model_prime_echeance,base.group_user,1,0,0,0
access_prime_echeance_admin,prime.echeance admin,model_prime_echeance,base.group_system,1,1,1,1
access_prime_recu,prime.recu,model_prime_recu,base.group_user,1,0,0,0
access_prime_journal,prime.journal,model_prime_journal,base.group_user,1,0,0,0
"""

JOURNAL = '''\
    @api.model
    def _noter(self, contrat, operation, **valeurs):
        """Écrit une ligne au nom de la personne connectée, même si elle n'a pas le droit de créer dans le journal."""
        return self.sudo().create(
            {"contrat_id": contrat.id, "operation": operation, "auteur_id": self.env.uid, **valeurs}
        )

    def write(self, vals):
        raise UserError(self.env._("Une ligne du journal ne se modifie pas."))

    @api.ondelete(at_uninstall=False)
    def _unlink_interdit(self):
        raise UserError(self.env._("Une ligne du journal ne se supprime pas."))
'''

CONTRAT = '''\
    def write(self, vals):
        suivis = [champ for champ in ("montant_prime", "etat") if champ in vals]
        avant = {contrat: {champ: contrat[champ] for champ in suivis} for contrat in self}
        resultat = super().write(vals)
        for contrat, valeurs in avant.items():
            for champ, ancienne in valeurs.items():
                if contrat[champ] != ancienne:
                    self.env["prime.journal"]._noter(
                        contrat,
                        "modification",
                        champ=champ,
                        ancienne_valeur=str(ancienne),
                        nouvelle_valeur=str(contrat[champ]),
                    )
        return resultat
'''

ECHEANCE = '''\
    _contrat_date_unique = models.Constraint(
        "UNIQUE(contrat_id, date_echeance)", "Ce contrat a déjà une échéance à cette date."
    )

    @api.model
    def _cron_generer(self):
        self.generer(fields.Date.today())

    @api.model
    def generer(self, date_limite):
        """Crée les échéances manquantes jusqu'à `date_limite` comprise. Peut être relancée sans risque."""
        date_limite = fields.Date.to_date(date_limite)
        Echeance = self.sudo()
        for contrat in self.env["prime.contrat"].search([("etat", "=", "vigueur")]):
            fin = min(date_limite, contrat.date_fin or date_limite)
            connues = set(contrat.echeance_ids.mapped("date_echeance"))
            rang, date = 0, contrat.date_debut
            while date <= fin:
                if date not in connues:
                    Echeance.create(
                        {"contrat_id": contrat.id, "date_echeance": date, "montant": contrat.montant_prime}
                    )
                    self.env["prime.journal"]._noter(contrat, "echeance", detail=f"Échéance du {date}")
                rang += 1
                # Toujours à partir de la première date : le 31 redevient le 31 après un mois court.
                date = contrat.date_debut + relativedelta(months=rang * int(contrat.periodicite))
        return True

    def encaisser(self, montant, reference, moyen, date_paiement):
        """Appelée par la plateforme et par le guichet, pour une seule échéance.

        Rend {"accepte": bool, "recu": id du reçu ou False, "motif": texte ou False}.
        """
        self.ensure_one()
        echeance = self.sudo()
        echeance.lock_for_update()
        reference = (reference or "").strip()
        existant = self.env["prime.recu"].sudo().search([("reference", "=", reference)], limit=1)
        if existant and existant.echeance_id == echeance and existant.montant == montant:
            return {"accepte": True, "recu": existant.id, "motif": False}
        motif = False
        if not reference:
            motif = "Référence de transaction absente"
        elif existant:
            motif = "Référence déjà utilisée"
        elif echeance.etat == "payee":
            motif = "Échéance déjà payée"
        elif montant != echeance.montant:
            motif = f"Montant reçu {montant}, montant attendu {echeance.montant}"
        if motif:
            detail = f"Référence {reference or 'vide'} : {motif}"
            self.env["prime.journal"]._noter(echeance.contrat_id, "refus", detail=detail)
            return {"accepte": False, "recu": False, "motif": motif}
        date_paiement = fields.Date.to_date(date_paiement)
        recu = self.env["prime.recu"].sudo().create(
            {
                "name": self.env["ir.sequence"].sudo().next_by_code("prime.recu", sequence_date=date_paiement),
                "echeance_id": echeance.id,
                "montant": montant,
                "reference": reference,
                "moyen": moyen,
                "date_paiement": date_paiement,
            }
        )
        echeance.etat = "payee"
        detail = f"Reçu {recu.name}, référence {reference}"
        self.env["prime.journal"]._noter(echeance.contrat_id, "encaissement", detail=detail)
        return {"accepte": True, "recu": recu.id, "motif": False}
'''

RECU = '''\
    _numero_unique = models.Constraint("UNIQUE(name)", "Ce numéro de reçu existe déjà.")
    _reference_unique = models.Constraint("UNIQUE(reference)", "Cette transaction a déjà un reçu.")

    def write(self, vals):
        raise UserError(self.env._("Un reçu émis ne se modifie pas."))

    @api.ondelete(at_uninstall=False)
    def _unlink_interdit(self):
        raise UserError(self.env._("Un reçu émis ne se supprime pas."))
'''

SEQUENCE = """\
<?xml version="1.0" encoding="utf-8"?>
<odoo noupdate="1">
    <record id="sequence_recu" model="ir.sequence">
        <field name="name">Reçus de prime</field>
        <field name="code">prime.recu</field>
        <field name="prefix">REC/%(range_year)s/</field>
        <field name="padding">5</field>
        <field name="implementation">no_gap</field>
        <field name="use_date_range" eval="True"/>
        <field name="company_id" eval="False"/>
    </record>
</odoo>
"""


def _complete(fichier, repere, suite, imports=None):
    code = (DEPART / "models" / fichier).read_text(encoding="utf-8")
    code = code[: code.index(repere)] + suite
    if imports:
        code = code.replace("from odoo import fields, models\n", imports, 1)
    return code


IMPORTS = "from odoo import api, fields, models\nfrom odoo.exceptions import UserError\n"
FILES = {
    "primes_recurrentes/security/ir.model.access.csv": ACCES,
    "primes_recurrentes/models/journal.py": _complete("journal.py", "    # À écrire", JOURNAL, IMPORTS).replace(
        'ondelete="cascade"', 'ondelete="restrict"'
    ),
    "primes_recurrentes/models/contrat.py": _complete("contrat.py", "    # À écrire", CONTRAT),
    "primes_recurrentes/models/echeance.py": _complete(
        "echeance.py", "    @api.model\n    def _cron_generer", ECHEANCE
    ).replace("from odoo.exceptions import UserError\n", ""),
    "primes_recurrentes/models/recu.py": _complete("recu.py", "    # À écrire", RECU, IMPORTS),
    "primes_recurrentes/data/sequence.xml": SEQUENCE,
    "primes_recurrentes/__manifest__.py": (DEPART / "__manifest__.py")
    .read_text(encoding="utf-8")
    .replace('        "data/ir_cron.xml",\n', '        "data/sequence.xml",\n        "data/ir_cron.xml",\n'),
}
