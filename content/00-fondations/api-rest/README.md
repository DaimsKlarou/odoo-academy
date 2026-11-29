# F3. HTTP et conception d'API

**Objectif** : savoir concevoir, sécuriser et consommer des API, et choisir la bonne façon d'intégrer
Odoo avec un autre logiciel.
**Durée indicative** : 18 h · **Compétence** : API et intégrations

## Modules

### 1. HTTP en profondeur
- Requête et réponse, méthodes, en-têtes, codes de statut, cookies, cache, HTTPS.
- Outils : client HTTP intégré au lab, `curl`, onglet Réseau du navigateur.

### 2. Les principes REST
- Ressources et URL, verbes, statuts, représentation JSON.
- **Idempotence** (GET, PUT, DELETE) et pourquoi elle compte quand le réseau coupe.
- Pagination, filtres, tri ; erreurs structurées ; versionnement (`/v1/`).
- REST, RPC, GraphQL, webhooks : quand choisir quoi.

### 3. Sécurité des API
- Authentification : clés API, OAuth2 (flux client credentials, authorization code), JWT et leurs limites.
- Autorisation, limitation de débit, CORS, validation des entrées (règles 6, 7, 12 et 17 du référentiel sécurité).

### 4. Documenter une API
- OpenAPI : décrire une API, générer la documentation, contrat entre équipes.

### 5. Les API d'Odoo
- XML-RPC et JSON-RPC (`/xmlrpc/2`, `/jsonrpc`) : historiques, très présents chez les clients,
  **dépréciés depuis Odoo 19**.
- **API JSON-2** (`/json/2/<modèle>/<méthode>`) avec clé API : la voie à privilégier en 19.
- Ce que ces API exposent réellement : les méthodes de l'ORM avec les droits de l'utilisateur de la clé.
- **Lab** : écrire un client Python qui synchronise des clients et des commandes avec JSON-2.

### 6. Concevoir une API REST au-dessus d'Odoo
- Quand exposer ses propres routes (contrôleurs) plutôt que l'API générique : contrat stable pour le
  partenaire, champs maîtrisés, logique métier côté serveur.
- Utilisateur technique dédié, droits minimaux, journalisation des appels.
- **Lab** : concevoir et implémenter `/api/v1/orders` (liste paginée, création idempotente avec clé
  d'idempotence, erreurs propres), documentée en OpenAPI.

### 7. Consommer des API depuis Odoo
- `requests` avec délais d'attente et nouvelles tentatives ; jamais d'appel externe lent dans une transaction
  utilisateur ; files d'attente avec des crons ; webhooks entrants signés.
- **Lab** : intégrer un faux service de paiement mobile (fourni dans le lab), avec webhook de confirmation.

## Ticket client
« Notre boutique en ligne crée des commandes en double dans Odoo quand le réseau est lent. »
Cause : création non idempotente et nouvelles tentatives côté boutique. Solution : clé d'idempotence,
contrainte d'unicité, réponse 200 sur une requête rejouée.
