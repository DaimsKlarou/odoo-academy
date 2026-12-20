# Référentiel sécurité — Odoo Academy

27 règles de sécurité applicables à la plateforme (PWA Next.js, API FastAPI, labs Odoo par apprenant).
Inspiré d'une checklist générique de sécurité web (vidéo de référence), adapté à notre architecture.

Chaque règle indique **où** elle s'applique, **comment** la mettre en œuvre, et **comment la vérifier**
(test automatisé en CI ou contrôle manuel). Une règle n'est « faite » que si sa vérification passe.

Légende des composants : `WEB` = PWA Next.js · `API` = FastAPI · `LAB` = conteneurs Odoo des apprenants ·
`INFRA` = serveurs, Kubernetes, réseau · `REPO` = dépôt git et CI.

---

## A. Identité et accès

### 1. Une vraie authentification côté serveur — `API`
- Session vérifiée par l'API à chaque requête ; le front n'est jamais la source de vérité.
- Jetons courts (access 15 min) + refresh token rotatif stocké en cookie (voir règle 16).
- Comptes désactivables ; MFA (TOTP) obligatoire pour les rôles formateur et admin.
- **Vérif.** : test API — toute route protégée renvoie 401 sans session, 401 avec un jeton expiré ou révoqué.

### 2. Mots de passe hachés — `API`
- Argon2id (`argon2-cffi`), paramètres OWASP ; jamais de hash maison, jamais de mot de passe en clair ni dans les logs.
- Politique : 12 caractères minimum, vérification contre les mots de passe compromis (k-anonymity HIBP, optionnel).
- **Vérif.** : test unitaire — la colonne stockée commence par `$argon2id$` ; grep CI : aucun champ `password` loggé.

### 3. Cloisonnement des données (anti-IDOR) — `API`
- Chaque requête filtre par propriétaire : un apprenant ne lit que **ses** labs, soumissions, notes.
- Identifiants publics non devinables (UUID) ; contrôle d'appartenance dans une dépendance FastAPI commune, pas route par route.
- **Vérif.** : test — l'apprenant A demande la soumission de B → 404.

### 4. Routes d'administration verrouillées — `API` `WEB`
- RBAC : `apprenant`, `mentor`, `formateur`, `admin`. Les routes `/admin` vérifient le rôle **côté API**.
- Masquer un bouton dans le front n'est pas une protection.
- **Vérif.** : test — un apprenant appelle chaque route admin → 403.

### 5. Liens de réinitialisation qui expirent — `API`
- Jeton aléatoire 256 bits, stocké haché, usage unique, validité 15 min ; tous les jetons précédents invalidés.
- Réponse identique que l'e-mail existe ou non (pas d'énumération de comptes).
- **Vérif.** : test — jeton réutilisé ou âgé de 16 min → refusé.

### 6. Limitation de débit — `API` `INFRA`
- Login : 5 tentatives / 15 min par compte et par IP, puis blocage progressif.
- API générale : quota par utilisateur ; création de labs : quota par apprenant (coûteux en ressources).
- Au niveau Ingress (Nginx `limit_req`) et dans l'API (Redis).
- **Vérif.** : test — 6ᵉ login raté → 429.

## B. Données et entrées

### 7. Validation de toutes les entrées côté serveur — `API`
- Schémas Pydantic stricts (types, bornes, longueurs, énumérations) ; rejet de tout champ inconnu.
- Exemple de la vidéo : quantité `-3` acceptée par le front → doit être refusée par l'API.
- **Vérif.** : tests de propriétés (Hypothesis) sur les schémas sensibles.

### 8. Requêtes paramétrées — `API`
- SQLAlchemy / requêtes liées uniquement ; interdiction de concaténer du SQL.
- Les exercices SQL des apprenants s'exécutent **dans leur lab**, avec un rôle PostgreSQL en lecture seule, jamais sur la base plateforme.
- **Vérif.** : Bandit/Semgrep en CI (règles injection SQL) ; test `' OR 1=1 --` sur la recherche.

### 9. Protection XSS — `WEB` `API`
- Rendu React échappé par défaut ; `dangerouslySetInnerHTML` interdit sauf Markdown passé par un assainisseur (DOMPurify / rehype-sanitize).
- Énoncés, commentaires, réponses libres : assainis à l'affichage.
- **Vérif.** : test — un commentaire `<script>` s'affiche comme du texte ; règle ESLint bloquante.

### 10. Valeurs critiques recalculées côté serveur — `API`
- Ne jamais faire confiance à une valeur envoyée par le client : notes, XP, prix (si offres payantes), statut d'un exercice.
- Le correcteur calcule le score ; le front l'affiche seulement.
- **Vérif.** : test — envoyer `score=100` dans une soumission → ignoré.

### 11. Contrôle des fichiers envoyés — `API`
- Liste blanche de types (vérifiés par signature, pas par extension), taille max (10 Mo par défaut), antivirus (ClamAV) pour les livrables.
- Stockage hors webroot (objet S3/MinIO), noms régénérés, téléchargement via URL signée courte.
- **Vérif.** : test — `facture.exe` renommé `.png` → refusé ; fichier de 11 Mo → refusé.

### 12. Webhooks vérifiés — `API`
- Signature HMAC + horodatage (anti-rejeu) pour tout webhook entrant (paiement, SSO, CI).
- **Vérif.** : test — webhook sans signature ou rejoué après 5 min → 401.

## C. Navigateur et transport

### 13. HTTPS imposé — `INFRA`
- TLS 1.2+ (cert-manager + Let's Encrypt), redirection 80 → 443, HSTS avec preload.
- Aussi pour les labs : chaque lab est servi sous `https://<session>.labs.<domaine>`.
- **Vérif.** : `testssl.sh` en CI de déploiement, note A minimum.

### 14. En-têtes de sécurité — `WEB` `INFRA`
- `Content-Security-Policy` (stricte, nonces), `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`,
  `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`.
- `frame-ancestors` : la PWA peut intégrer **uniquement** les sous-domaines de labs ; les labs n'acceptent que la PWA comme parent.
- Exception documentée (carte 3D de l'Aventure) : `connect-src` et `img-src` autorisent les tuiles publiques, gratuites
  et sans clé de `https://tiles.openfreemap.org` (fond de carte) et du seul dossier
  `https://s3.amazonaws.com/elevation-tiles-prod/terrarium/` (relief). Aucune donnée de l'apprenant n'y est envoyée,
  mais ces services voient son adresse IP. Le worker MapLibre est servi par la PWA (`worker-src 'self'`, pas de blob).
  Liste unique : `MAP_TILE_ORIGINS` dans `apps/web/src/proxy.ts`.
- **Vérif.** : test E2E qui lit les en-têtes de chaque type de réponse.

### 15. Cookies sécurisés — `API`
- `HttpOnly`, `Secure`, `SameSite=Lax` (ou `Strict` pour l'admin), préfixe `__Host-`.
- Cookie d'accès aux labs distinct, limité au domaine des labs, signé et lié à la session.
- **Vérif.** : test E2E sur les attributs des cookies.

### 16. Protection CSRF — `API`
- Jeton CSRF (double-submit) pour toute requête modifiant l'état authentifiée par cookie, en plus de `SameSite`.
- **Vérif.** : test — POST sans jeton → 403.

### 17. CORS restreint — `API`
- Origines autorisées explicites (domaine de la PWA) ; jamais `*` avec credentials.
- **Vérif.** : test — requête depuis une origine tierce → pas d'en-tête `Access-Control-Allow-Origin`.

## D. Secrets et configuration

### 18. Aucune clé d'API dans le front — `WEB`
- Seules les variables `NEXT_PUBLIC_*` sont exposées, et elles ne contiennent **aucun secret**.
- Les appels à des services tiers (IA de correction, e-mail, paiement) passent par l'API.
- **Vérif.** : CI — scan du bundle JS de build à la recherche de motifs de secrets.

### 19. Variables d'environnement séparées public / serveur — `REPO` `INFRA`
- `.env` jamais commité ; `.env.example` sans valeurs réelles.
- En production : secrets Kubernetes chiffrés (Sealed Secrets ou External Secrets + coffre), rotation documentée.
- **Vérif.** : `.gitignore` + hook pre-commit (gitleaks).

### 20. Mode debug désactivé en production — `API` `WEB` `LAB`
- FastAPI `debug=False`, pages d'erreur génériques avec identifiant de corrélation ; détails uniquement dans les logs.
- Odoo des labs « production-like » : `list_db = False`, `admin_passwd` aléatoire par lab, `proxy_mode = True`, `dbfilter` strict.
  (Exception volontaire : certains labs de **débogage** activent le mode développeur — c'est l'exercice, et le lab est isolé.)
- **Vérif.** : test — une erreur 500 ne renvoie ni trace, ni chemin, ni requête SQL.

### 21. Aucun fichier sensible exposé — `INFRA` `WEB`
- Le serveur ne sert que le dossier de build ; blocage explicite de `/.git`, `/.env*`, `*.sql`, `*.bak`, `*.dump`.
- Les dumps de bases modèles des labs ne sont jamais servis en HTTP.
- **Vérif.** : scan automatisé post-déploiement de ces chemins → 404.

### 22. Historique git sans secret — `REPO`
- gitleaks en pre-commit **et** en CI sur tout l'historique.
- **Vérif.** : job CI `gitleaks detect --log-opts="--all"` bloquant.

### 23. Révocation et remplacement des clés compromises — `INFRA`
- Procédure écrite : révoquer → générer → déployer → vérifier que l'ancienne clé renvoie 401 → consigner l'incident.
- Toute clé trouvée dans l'historique git est considérée compromise, même après suppression du commit.
- **Vérif.** : exercice de rotation trimestriel.

## E. Dépendances

### 24. Dépendances vulnérables mises à jour — `REPO`
- Dependabot/Renovate ; `pip-audit` et `npm audit --audit-level=high` bloquants en CI ; scan d'images (Trivy) pour l'image Odoo des labs.
- **Vérif.** : CI rouge si une vulnérabilité haute ou critique est connue.

### 25. Paquets inutilisés supprimés — `REPO`
- `depcheck` (JS), `deptry` (Python) ; images minimales (distroless ou slim).
- **Vérif.** : job CI mensuel.

## F. Supervision et audit

### 26. Journalisation et détection des activités suspectes — `API` `INFRA`
- Journal d'audit des événements de sécurité : connexions, échecs, changements de rôle, accès admin, création et destruction de labs, commandes sensibles dans les terminaux.
- Alertes (Alertmanager) : rafale d'échecs de connexion, apprenant qui crée trop de labs, trafic sortant inattendu depuis un lab, CPU d'un lab saturé longtemps (minage).
- Logs centralisés (Loki), sans donnée sensible, conservés 90 jours.
- **Vérif.** : test — 5 échecs en 2 s déclenchent une alerte.

### 27. Audit complet et tests de protection avant chaque lancement — tous
- Avant toute mise en production : passage de la checklist (`checklist-lancement.md`), scan DAST (OWASP ZAP) sur la préproduction, rapport (`modele-rapport-audit.md`).
- Pentest externe avant ouverture au public.
- **Vérif.** : le rapport signé est une condition de la mise en production.

---

## G. Notifications et suivi d'activité

Complète les règles 18, 19 et 26 pour la fonctionnalité décrite dans `docs/produit/notifications-progression.md`.

- **N1. Clés VAPID** : la clé privée Web Push est un secret serveur (coffre de secrets, rotation documentée) ;
  seule la clé publique est exposée au navigateur.
- **N2. Consentement** : push et e-mails de rappel uniquement après consentement explicite, révocable à tout
  moment dans les réglages ; lien de désinscription dans chaque e-mail.
- **N3. Données minimales** : les pulsations d'activité ne contiennent que la source et l'horodatage, jamais le
  contenu tapé ; les abonnements push sont supprimés à la désinscription ou à la suppression du compte.
- **N4. Anti-triche** : le temps actif est crédité côté serveur, au plus 30 s par pulsation, pulsations en
  double ignorées (règle 10).
- **Vérif.** : test — un abonnement push supprimé ne reçoit plus rien ; 4 onglets ouverts ne créditent pas
  plus de temps qu'un seul.

## H. Spécifique aux labs (au-delà de la vidéo)

Les labs exécutent du code écrit par les apprenants et ouvrent un terminal : c'est le risque principal de la plateforme.
Ces règles complètent les 27 précédentes et sont détaillées dans `docs/infra/serveurs.md`.

- **L1. Isolation forte** : runtime gVisor ou Kata, pas de conteneur privilégié, pas de montage du socket Docker de l'hôte.
- **L2. Réseau fermé** : NetworkPolicy « tout refuser » ; sortie Internet bloquée par défaut, ouverte au cas par cas vers un miroir (PyPI, apt) pour les labs qui en ont besoin.
- **L3. Quotas** : CPU, RAM, disque, nombre de processus par lab ; durée de vie maximale ; arrêt après inactivité.
- **L4. Aucun secret plateforme dans un lab** : le lab ne connaît ni la base plateforme, ni les clés de l'API.
- **L5. Correcteurs hors du lab** : le script de correction s'exécute dans un conteneur à part qui interroge le lab ; l'apprenant ne peut ni le lire ni le modifier.
- **L6. Labs DevOps imbriqués** (Docker, Kubernetes) : uniquement dans des machines virtuelles légères dédiées (Kata, Firecracker ou vcluster sur pool isolé), jamais sur les nœuds de la plateforme.
- **L7. Espace de code confiné** (`docs/infra/espace-de-code.md`) : l'API n'accepte que des chemins sous le dossier du module du lab (segments en minuscules, extensions autorisées, 6 niveaux, 128 Kio par fichier, 80 fichiers, 1 Mio au total), jamais de chemin saisi tel quel dans une commande, et seul le propriétaire de la session y accède (404 sinon, écritures protégées par CSRF).
- **L8. Application du code bornée** : le code de l'apprenant s'installe dans un second processus Odoo **du même conteneur** (mêmes limites que le lab : capacités retirées, 512 processus, 1200 Mo, réseau fermé), arrêté après 150 s, une application à la fois par lab, 30 par 10 minutes par utilisateur. Un code qui ne s'installe pas ne touche jamais le serveur en cours. Limite connue : pas de quota de disque sur le volume du module (borné par la durée de vie du lab) ; en production, quotas XFS sur le disque des labs.
- **L9. Aucun contenu de lab dans les journaux** : l'audit garde l'identifiant du lab et « ok » ou « échec » ; ni le contenu des fichiers de l'apprenant, ni la sortie d'Odoo n'y sont écrits. Les traces renvoyées à l'apprenant ne montrent que les étapes de son propre code.
- **L10. Un lab se mérite** : un lab de cours n'est visible, ouvrable, préchargeable et démarrable que si l'apprenant a terminé toutes les leçons du module (ou réussi son test de niveau) pour sa version d'Odoo. Le contrôle est fait **côté serveur** (liste, détail, préparation, démarrage : 403 sinon) ; l'interface n'est qu'un confort.
