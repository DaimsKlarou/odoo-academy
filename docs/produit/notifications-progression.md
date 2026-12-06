# Notifications et progression réelle

Deux objectifs :
1. **Régularité** : l'apprenant travaille au moins **30 minutes par jour**.
2. **Preuve de progrès** : l'apprenant voit qu'il progresse vraiment, pas qu'il accumule des points.

Voir aussi : [mecaniques.md](mecaniques.md).

---

## 1. Objectif quotidien

- Valeur par défaut et minimum : **30 minutes de temps actif par jour**. L'apprenant peut viser plus
  (45, 60, 90 min), pas moins.
- Jour calculé dans le **fuseau horaire de l'apprenant** (par défaut Africa/Abidjan).
- Anneau de progression du jour toujours visible dans l'en-tête (ex. « 18 / 30 min »).

### Mesure du temps actif
Le temps compte seulement quand l'apprenant travaille vraiment :
- l'onglet est visible (`document.visibilityState === "visible"`) ;
- **et** il y a eu une interaction (clavier, souris, défilement, saisie dans le terminal ou l'éditeur)
  dans les **2 dernières minutes**, ou un lab exécute une commande lancée par l'apprenant.

Le navigateur envoie une **pulsation** toutes les 30 s pendant l'activité. Le serveur crédite au maximum
30 s par pulsation et ignore les pulsations en double ou trop rapprochées : on ne peut pas gonfler son temps
en ouvrant plusieurs onglets (règle 10 du référentiel sécurité).

### Série (streak)
- +1 jour à chaque objectif quotidien atteint.
- **Un « gel » de série par semaine**, utilisé automatiquement si un jour est manqué, pour ne pas
  décourager après un empêchement.
- Trophées de série : 7, 30, 100 jours.

## 2. Notifications

### Canaux
| Canal | Usage | Remarque |
|---|---|---|
| Centre de notifications (cloche) | Tout | Toujours disponible, historique 30 jours |
| Push (PWA, Web Push + VAPID) | Rappels et événements importants | **Sur iPhone : uniquement si la PWA est installée sur l'écran d'accueil (iOS 16.4 ou plus récent)** |
| E-mail | Secours et bilan hebdomadaire | Lien de désinscription dans chaque e-mail |

> **État de livraison (06/12/2026)** : la **cloche** existe, avec les types `grade`, `certificat` et `mention`
> (voir le §6). Le seul message envoyé par e-mail est le rappel quotidien (`app/rappels.py`). Le push, les autres
> rappels et le type `defi` restent à faire.

### Types de notifications
| Notification | Quand | Canaux |
|---|---|---|
| Rappel quotidien | À l'heure choisie (défaut 18 h), **seulement si l'objectif du jour n'est pas atteint** | Push, cloche |
| Série en danger | 20 h, si une série ≥ 3 jours risque de s'arrêter | Push, cloche |
| Reprise | Après 3 jours sans activité : un seul e-mail, ton encourageant, proposition d'une leçon courte | E-mail |
| Palier ou grade débloqué, entretien disponible | Immédiatement | Push, cloche |
| Correction d'un livrable disponible | Quand le mentor ou le correcteur a fini | Push, cloche |
| Lab bientôt arrêté | 5 min avant l'arrêt pour inactivité | Cloche (dans l'application) |
| Révisions du jour | Le matin, s'il y a des questions de rappel en attente | Cloche |
| Bilan hebdomadaire | Lundi matin | E-mail, cloche |

### Règles pour ne pas harceler
- **Consentement explicite** pour le push et l'e-mail, demandé au bon moment (après la première leçon
  validée), jamais au premier chargement de page.
- Heures calmes (par défaut 21 h – 7 h) : aucune notification push.
- **Au plus 2 notifications push par jour.**
- Chaque type est désactivable séparément dans les réglages.
- Après 3 rappels ignorés de suite, les rappels quotidiens passent à un tous les 2 jours.

## 3. Progression réelle

### Principe : l'XP récompense le travail validé, jamais le temps passé
| Source | XP |
|---|---|
| Leçon validée (≥ 70 %) | 20 à 60 selon la durée |
| Exercice de la salle d'entraînement | 15, plafonné à 300 par catégorie |
| Ticket client | Barème de `mecaniques.md`, bonus jusqu'à +45 % |
| Entretien réussi | 500 |
| Temps passé | **0** (sert uniquement à l'objectif quotidien) |

### Maîtrise par compétence (radar à 8 axes)
Axes : **Fonctionnel, Python, ORM et base de données, Web/OWL, API et intégrations, Infra et DevOps,
Données et KPI, Pilotage de projet**.

Chaque exercice, leçon ou ticket est rattaché à une ou plusieurs compétences, avec une difficulté (1 à 5).
La maîtrise d'une compétence (0 à 100 %) est calculée à partir des **résultats corrigés automatiquement** :
- pondérée par la difficulté (un ticket P1 réussi pèse plus qu'un QCM) ;
- les résultats récents pèsent plus que les anciens ;
- **elle baisse si l'apprenant échoue aux révisions** : elle mesure ce qu'il sait aujourd'hui, pas ce qu'il
  a su un jour.

### Révisions espacées
- Chaque notion validée génère des questions de rappel courtes, proposées à **J+3, J+7, J+21 puis J+60**.
- Réussie : l'intervalle suivant s'allonge. Ratée : la notion revient le lendemain et la maîtrise baisse.
- 5 minutes par jour suffisent ; elles comptent dans l'objectif quotidien.

C'est la preuve la plus solide que l'apprenant **retient**, et pas seulement qu'il a cliqué.

### Tableau de progression
- Calendrier des minutes par jour sur 12 mois (une case par jour, plus foncée quand l'apprenant a travaillé plus).
- Courbe de maîtrise de chaque compétence dans le temps.
- « Cette semaine » comparé à « la semaine dernière » : minutes, leçons, tickets, maîtrise.
- **Temps estimé avant le prochain entretien**, calculé sur le rythme réel des 14 derniers jours.

### Bilan hebdomadaire (exemple)
> Cette semaine : 3 h 40 de formation sur 6 jours (série : 12 jours).
> Votre maîtrise **ORM et base de données** est passée de 35 % à 48 %. 3 tickets résolus, dont 1 P1 dans le SLA.
> À revoir : les règles d'accès (2 révisions ratées).
> À ce rythme, l'entretien **Développeur Odoo junior** est accessible dans environ 9 jours.

## 4. Ébauche du modèle de données (API)

| Table | Champs principaux |
|---|---|
| `activity_heartbeat` | user_id, at, source (lecon, lab, editeur, terminal), seconds_credited |
| `daily_activity` | user_id, day, active_seconds, goal_seconds, goal_met |
| `streak` | user_id, current, best, freezes_left, week_of_last_freeze |
| `skill` | code, name (les 8 axes) |
| `skill_evidence` | user_id, skill_code, source_type, source_id, difficulty, score, at |
| `skill_mastery` | user_id, skill_code, mastery, updated_at (recalculée à partir des preuves) |
| `review_item` | user_id, notion_id, due_at, interval_days, ease, last_result |
| `notification` | user_id, type, payload, created_at, read_at, channels_sent |
| `push_subscription` | user_id, endpoint, keys (chiffrées), user_agent, created_at |
| `notification_preference` | user_id, type, push, email, quiet_start, quiet_end, reminder_time |

Le calcul de la maîtrise et l'envoi des rappels tournent dans des **tâches planifiées côté API**
(workers), jamais dans le navigateur.

## 5. Confidentialité et sécurité

- Les pulsations ne contiennent que la source et l'horodatage, jamais le contenu tapé.
- Les abonnements push sont supprimés quand l'apprenant se désabonne ou supprime son compte.
- La clé privée VAPID est un secret serveur (règles 18 et 19) ; seule la clé publique va au navigateur.
- Le temps, la série et la maîtrise sont visibles par l'apprenant et ses mentors, **pas** par les autres apprenants.

## 6. Livré : cloche de notifications et photo de profil (06/12/2026)

### Cloche (en-tête, à la place du nom affiché)
- **API** : `GET /me/notifications?limit=` (1 à 50, 20 par défaut) renvoie `{unread, items[{id, kind, payload,
  created_at, read}]}` ; `POST /me/notifications/lues` marque comme lues toutes les notifications **de la personne
  connectée** (jamais celles d'une autre).
- **Types produits aujourd'hui** :
  - `grade` et `certificat` : à la réussite d'un entretien, dans la même transaction que le grade et le certificat
    (jamais l'un sans l'autre). Un entretien échoué ne notifie rien.
  - `mention` : un message de la discussion contenant `@pseudo`. Seules sont prévenues les personnes **actives** qui
    **peuvent lire l'espace** (grade suffisant, ou équipe pédagogique) : une mention ne révèle pas un espace fermé.
    Jamais l'auteur, insensible à la casse, une adresse e-mail n'est pas une mention, au plus **5 personnes par
    message** (anti-inondation).
  - `defi` : **réservé**. Pour l'émettre, appeler `notify(db, user_id, "defi", {...}, now)` (`app/notifications.py`)
    et ajouter son texte dans `describe()` de `components/notification-bell.tsx`.
- **Historique de 30 jours** : les lignes plus anciennes ne sont jamais renvoyées, et celles d'une personne sont
  effacées à chaque nouvelle notification qui la concerne (requête indexée sur `user_id, created_at`). Il n'y a donc
  pas de tâche planifiée supplémentaire ; une personne qui ne reçoit plus rien garde ses anciennes lignes
  (invisibles) jusqu'à la suppression de son compte, qui les efface en cascade.
- **Affichage** : relève toutes les 30 s, **seulement quand l'onglet est visible**, et au retour sur l'onglet ;
  pastille avec le nombre de non lues (99+ au-delà) ; « Tout marquer comme lu » ; Échap, clic extérieur ou sortie du
  focus ferment le panneau. Une coupure réseau est sans effet : la cloche garde son état et réessaie.
- **Limite connue** : chaque onglet visible fait une requête indexée toutes les 30 s. C'est largement suffisant pour
  des milliers d'apprenants ; au-delà de quelques dizaines de milliers de personnes connectées en même temps, passer
  à des événements poussés par le serveur (SSE ou WebSocket) au lieu de la relève.
- **Écart avec l'ébauche du §4** : la table `notifications` n'a ni `channels_sent` (pas de push ni d'e-mail pour
  l'instant) ni `notification_preference`.

### Photo de profil
- **API** : `PUT /me/avatar` (corps = image brute JPEG, PNG ou WebP), `GET /me/avatar`, `DELETE /me/avatar` ;
  `users.avatar_version` vaut 0 sans photo et augmente à chaque changement (il renouvelle l'image en cache).
- **Contrôle du fichier envoyé** (règle 11) : type vérifié **par signature** (ni extension ni en-tête), 2 Mo au
  maximum côté serveur, 25 mégapixels au maximum, GIF et SVG refusés, puis décodage, recadrage carré, réduction à
  256 x 256 et **réencodage WebP** : EXIF, position GPS et contenu actif sont écartés. 10 changements par heure au
  plus, jeton CSRF obligatoire. Le navigateur recadre déjà la photo à 256 px avant l'envoi : une photo de téléphone de
  plusieurs Mo (10 Mo maximum) passe donc sans dépasser la limite du serveur.
- **Confidentialité** : la photo n'est lisible que par **son propriétaire** (`Cache-Control: private, no-cache`,
  `nosniff`). La montrer aux autres (classement, discussion, défis) demandera une route dédiée avec une règle de
  visibilité et le consentement de la personne.
- **Stockage** : table `user_avatars` (quelques dizaines de Ko par photo) ; suppression en cascade avec le compte.
  À migrer vers un stockage objet si la volumétrie le justifie.
- **Interface** : l'avatar (photo, ou initiales sur fond coloré par défaut) ouvre un menu avec le nom, l'e-mail,
  « Ajouter/Changer la photo », Réglages, Console (équipe pédagogique) et Déconnexion. La photo est proposée, sans
  être obligatoire, à l'inscription et dans Réglages (section « Photo de profil »).
