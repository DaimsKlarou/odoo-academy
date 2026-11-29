# F4. L'ORM d'Odoo et l'optimisation des accès à la base

**Objectif** : écrire du code ORM correct **et** rapide, savoir ce qu'il produit en SQL, et diagnostiquer
les lenteurs.
**Durée indicative** : 24 h · **Compétence** : ORM et base de données

## Modules

### 1. Qu'est-ce qu'un ORM ?
- Correspondance objet-relationnel ; Active Record et Data Mapper ; avantages et pièges (abstraction qui fuit).
- L'ORM d'Odoo comparé à SQLAlchemy et Django ORM.

### 2. Modèles et champs
- `models.Model`, `TransientModel`, `AbstractModel` ; champs simples et relationnels ; `related`.
- Champs calculés : non stockés, stockés (`store=True`), dépendances (`@api.depends`), recalcul.
- Contraintes Python et SQL ; `index=True` et ses variantes (`btree_not_null`, `trigram`).

### 3. Recordsets et environnement
- `self.env`, `env.user`, `env.company`, `env.context` ; `sudo()`, `with_context()`, `with_company()`.
- Opérations sur recordsets : `mapped`, `filtered`, `sorted`, union et intersection.

### 4. Lire et chercher
- `search`, `search_count`, `search_fetch` (lecture en une requête), `browse`, `read`, `search_read`.
- **Domaines** : syntaxe, opérateurs, chemins pointés (`partner_id.country_id.code`) et les jointures produites.
- Regroupements : `_read_group` (côté serveur) et `formatted_read_group` ; **`read_group` est déprécié en 19**.
- **Lab** : écrire chaque requête, puis lire le SQL généré (`--log-level=debug_sql`).

### 5. Écrire
- `create` en lot (`@api.model_create_multi`, liste de dictionnaires), `write` sur un recordset entier, `unlink`.
- Commandes des champs x2many (`Command.create`, `Command.link`, `Command.set`…).
- `flush_model`, `invalidate_model` : quand l'ORM écrit vraiment en base, et pourquoi c'est important avant du SQL brut.

### 6. Le cache et le prefetch
- Comment l'ORM charge les champs par paquets pour tout un recordset (prefetch).
- **Le problème N+1** : une requête par enregistrement dans une boucle ; le reconnaître dans les logs,
  le corriger.
- **Lab** : un rapport fait 4 000 requêtes ; le ramener à moins de 20.

### 7. Sécurité et performances
- Les règles d'enregistrement ajoutent des conditions à chaque requête ; coût des règles mal écrites.
- `sudo()` : gain de vitesse et risque de sécurité ; le bon usage.

### 8. Quand sortir de l'ORM
- `self.env.cr.execute` avec `odoo.tools.SQL` (composition sûre, paramètres liés : règle 8 du référentiel).
- Vues SQL en lecture seule (`_auto = False`) pour les rapports.
- Ce qu'on perd : règles d'accès, cache, champs calculés, traçabilité. À justifier à chaque fois.

### 9. Mesurer
- Profileur Odoo (mode développeur → profilage), comptage de requêtes dans les tests (`assertQueryCount`).
- Lien vers F5 pour l'analyse côté PostgreSQL (`EXPLAIN ANALYZE`, index).

## Ticket client
« L'ouverture de la liste des factures prend 12 secondes depuis qu'on a ajouté la colonne "Marge". »
Cause : champ calculé non stocké qui lit les lignes facture par facture (N+1). Solution : calcul en lot avec
`_read_group`, ou champ stocké avec les bonnes dépendances ; mesure avant et après avec le profileur.
