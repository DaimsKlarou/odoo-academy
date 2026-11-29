# F5. PostgreSQL pour Odoo

**Objectif** : comprendre la base de données qui porte toutes les données du client, l'optimiser et
l'exploiter sans risque.
**Durée indicative** : 20 h · **Compétences** : ORM et base de données, Infra et DevOps

## Modules

### 1. Le modèle relationnel et SQL
- Tables, clés primaires et étrangères, jointures, agrégats, sous-requêtes, CTE, fonctions de fenêtrage.
- **Dans Odoo** : une table par modèle, tables de relation `many2many`, colonnes `create_uid`, `write_date`…
- **Lab** : répondre à des questions métier en SQL sur une base Odoo (lecture seule).

### 2. Transactions et concurrence
- ACID, **MVCC** : pourquoi les lectures ne bloquent pas les écritures.
- Niveaux d'isolation ; **Odoo ouvre ses transactions en REPEATABLE READ** : d'où les erreurs de
  sérialisation, et le fait qu'Odoo rejoue automatiquement la requête dans ce cas.
- Verrous, interblocages, `SELECT … FOR UPDATE` (séquences, crons).
- **Lab** : provoquer et analyser une erreur de sérialisation entre deux utilisateurs.

### 3. Index
- B-tree, index partiels, multicolonnes, `GIN` avec trigrammes pour les recherches `ilike`.
- **Dans Odoo** : `index=True`, `index='btree_not_null'`, `index='trigram'` ; index créés par le module ou à la main.
- Coût d'un index : écritures plus lentes, espace disque. Ne pas tout indexer.

### 4. Lire un plan d'exécution
- `EXPLAIN` et `EXPLAIN (ANALYZE, BUFFERS)` : Seq Scan, Index Scan, Nested Loop, Hash Join, estimation et réalité.
- `pg_stat_statements` : trouver les requêtes les plus coûteuses d'une base de production.
- **Lab** : la recherche de partenaires par référence est lente ; trouver la requête, lire le plan,
  créer l'index, mesurer.

### 5. Entretien de la base
- VACUUM, autovacuum, bloat, ANALYZE et statistiques.
- Taille des tables, tables qui grossissent (`mail_message`, `ir_attachment`, `bus_bus`), nettoyage.

### 6. Connexions et configuration
- `db_maxconn` côté Odoo, `max_connections` côté PostgreSQL, PgBouncer (et ses limites avec Odoo).
- Paramètres mémoire principaux (`shared_buffers`, `work_mem`, `effective_cache_size`).

### 7. Sauvegardes et reprise
- `pg_dump` / `pg_restore` (+ filestore), sauvegarde continue (WAL), restauration à un instant précis.
- Réplication et bases de lecture ; ce qu'Odoo supporte.
- **Lab** : restaurer la base d'un client à 10 h 32, juste avant une mauvaise manipulation.

## Ticket client
« La saisie des écritures se bloque plusieurs minutes chaque nuit vers 2 h. »
Cause : un cron lourd verrouille des lignes pendant une longue transaction. Diagnostic avec `pg_locks` et
`pg_stat_activity`, correction par traitement en lots avec commits intermédiaires.
