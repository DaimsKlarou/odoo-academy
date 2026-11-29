# F1. Architecture d'Odoo

**Objectif** : comprendre comment Odoo fonctionne de l'intérieur, pour savoir où chercher quand quelque
chose ne va pas et comment le dimensionner.
**Durée indicative** : 12 h · **Compétences** : Fonctionnel, Infra et DevOps

## Modules

### 1. Vue d'ensemble
- Architecture trois tiers : client web (OWL), serveur Python, PostgreSQL ; le filestore à côté.
- Ce qui se passe entre un clic dans le navigateur et une ligne en base : requête HTTP → routage →
  contrôleur → ORM → SQL → réponse JSON → rendu OWL.
- **Lab** : suivre une requête « ouvrir une commande de vente » dans les logs en mode `--log-level=debug_sql`.

### 2. Le serveur et `odoo-bin`
- Démarrage, options principales, fichier `odoo.conf` (`addons_path`, `db_*`, `workers`, `limit_*`,
  `proxy_mode`, `list_db`, `dbfilter`).
- Commandes : `server`, `shell`, `scaffold`, `db`, `-i`, `-u`, `--test-enable`, `--stop-after-init`.
- **Exercice** : écrire le `odoo.conf` d'une production à partir d'un cahier des charges.

### 3. Modules et registre
- Structure d'un module, `__manifest__.py` (dépendances, données, assets, `post_init_hook`).
- Chargement des modules, graphe de dépendances, registre des modèles par base.
- Données XML et CSV, `noupdate`, identifiants externes (`ir.model.data`).
- **Lab** : un module ne s'installe pas (dépendance circulaire, fichier manquant dans le manifeste) ; le réparer.

### 4. Couche HTTP
- Werkzeug, `odoo.http`, routes, sessions, `request.env`.
- Types `http` et `jsonrpc` (`type='json'` est un alias déprécié depuis la 19).
- Lien vers le parcours développement (contrôleurs) et F3 (API).

### 5. Processus : workers, crons, bus
- Mode multi-thread (développement) et mode **prefork** (`workers > 0`) ; pourquoi des processus et pas des
  threads (voir F2, le GIL).
- Worker gevent pour le longpolling/websocket (`gevent_port`) et le bus de notifications.
- Crons : `ir.cron`, `max_cron_threads`, verrouillage, crons longs.
- Limites mémoire et temps (`limit_memory_soft/hard`, `limit_time_cpu/real`) : ce qui tue un worker et pourquoi.
- **Exercice** : dimensionner `workers` et `db_maxconn` pour 60 utilisateurs simultanés sur 8 cœurs.

### 6. Multi-base, multi-société, multi-site
- `dbfilter` et sous-domaines ; `company_id`, règles multi-société ; sites web.

### 7. Assets et client web
- Bundles d'assets, mode `debug=assets`, compilation, cache ; lien vers le parcours OWL.

## Ticket client
« Depuis ce matin, Odoo affiche des erreurs aléatoires et certaines impressions PDF échouent. »
Cause : `limit_memory_hard` trop bas après l'ajout d'un rapport lourd ; les workers sont tués. L'apprenant lit
les logs, identifie le signal, ajuste la configuration et explique le compromis au client.
