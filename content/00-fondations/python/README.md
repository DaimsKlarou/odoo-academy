# F2. Python pour Odoo

**Objectif** : maîtriser Python comme langage (pas seulement « assez pour Odoo »), et comprendre pourquoi
Odoo est écrit comme il l'est.
**Durée indicative** : 30 h · **Compétence** : Python

## Modules

### 1. Le langage et son exécution
- CPython, bytecode, interpréteur ; à quoi sert Python et où il est utilisé.
- **Le GIL** : un seul thread exécute du Python à la fois → pourquoi Odoo passe en mode prefork
  (plusieurs processus) en production.
- Environnements virtuels, `pip`, `requirements.txt` d'Odoo.

### 2. Types et structures de données
- Types de base, mutabilité, listes, dictionnaires, ensembles, tuples ; complexité des opérations courantes.
- Compréhensions et expressions génératrices ; usage sur des recordsets (`mapped`, `filtered`, `sorted`).
- **Exercices** : katas de manipulation de données de ventes.

### 3. Fonctions
- Arguments positionnels, nommés, `*args`, `**kwargs` (omniprésents dans les surcharges Odoo :
  `def create(self, vals_list)`, `def write(self, vals)`).
- Fermetures, fonctions d'ordre supérieur.
- **Décorateurs** : comment ils fonctionnent, en écrire un ; lecture de `@api.depends`, `@api.constrains`,
  `@api.onchange`, `@api.model_create_multi`, `@http.route`.

### 4. Programmation orientée objet
- Classes, instances, attributs, propriétés, méthodes de classe et statiques.
- Héritage, `super()`, **MRO (ordre de résolution des méthodes)**.
- **Dans Odoo** : comment `_inherit` construit dynamiquement une classe à partir des classes de chaque module,
  et pourquoi l'ordre d'installation des modules change le résultat de `super()`.
- Méta-programmation légère : `type()`, descripteurs (les champs Odoo sont des descripteurs).
- **Lab** : deux modules surchargent la même méthode `action_confirm` ; prédire puis vérifier l'ordre d'exécution.

### 5. Exceptions et gestionnaires de contexte
- `try/except/finally`, exceptions personnalisées, chaînage.
- `UserError`, `ValidationError`, `AccessError` : quand utiliser laquelle.
- `with` : `self.env.cr.savepoint()`, `mute_logger` dans les tests.

### 6. Modules, paquets, imports
- Imports relatifs et absolus, `__init__.py`, imports circulaires ; structure d'un module Odoo.

### 7. Itérateurs, générateurs, mémoire
- Traiter de gros volumes sans tout charger : `split_every`, traitement par lots, `yield`.
- **Lab** : un import de 200 000 lignes fait exploser la mémoire du worker ; le réécrire par lots.

### 8. Dates, nombres, texte
- `datetime`, fuseaux horaires (Odoo stocke en UTC), `fields.Date` et `fields.Datetime`.
- Flottants et arrondis : pourquoi Odoo utilise `float_round`, `float_compare` et la précision décimale.
- Unicode, formats, traductions (`_()`, `self.env._`).

### 9. Tests et qualité
- `unittest`, assertions, fixtures ; `TransactionCase`, `HttpCase`, tags de test Odoo.
- Typage (`typing`), linters (ruff, pylint-odoo), formatage.

### 10. Performance
- Mesurer avant d'optimiser : `cProfile`, `timeit`, le profileur intégré d'Odoo.
- Coûts cachés : boucles sur des recordsets, appels ORM dans des boucles (lien avec F4).

## Ticket client
« Le calcul des commissions des commerciaux est faux d'un franc sur certaines factures. »
Cause : comparaison de flottants avec `==` et arrondi au mauvais moment. Correction avec `float_compare` et
la précision de la devise, plus un test qui reproduit le cas.
