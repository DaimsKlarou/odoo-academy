# Fondations techniques

Ces parcours enseignent les technologies sur lesquelles repose Odoo, **toujours à travers Odoo** : chaque
notion générale est immédiatement reliée à la façon dont Odoo l'utilise, puis pratiquée dans un lab.

| Parcours | Compétence du radar | Grade visé |
|---|---|---|
| [F1. Architecture d'Odoo](architecture-odoo/README.md) | Fonctionnel, Infra | 1 → 3 |
| [F2. Python](python/README.md) | Python | 1 → 4 |
| [F3. HTTP et conception d'API](api-rest/README.md) | API et intégrations | 3 → 5 |
| [F4. ORM](orm/README.md) | ORM et base de données | 3 → 5 |
| [F5. PostgreSQL](postgresql/README.md) | ORM et base de données, Infra | 4 → 6 |
| [F6. Enjeux et limites d'Odoo](enjeux-limites/README.md) | Pilotage de projet | 5 → 7 |

## Format commun d'un module

1. **Le concept général** : ce que c'est, à quoi ça sert, hors d'Odoo.
2. **Dans Odoo** : où et comment Odoo l'utilise, en lisant le vrai code source d'Odoo 19.
3. **Exercices** corrigés automatiquement (70 % pour valider).
4. **Lab** sur une instance Odoo réelle.
5. **Ticket client** qui oblige à mobiliser la notion pour résoudre un vrai problème.

Les versions citées (Odoo 19, Python 3.12, PostgreSQL 16+) sont celles des labs ; les leçons signalent
les différences avec Odoo 17 et 18, que les apprenants rencontreront chez les clients.
