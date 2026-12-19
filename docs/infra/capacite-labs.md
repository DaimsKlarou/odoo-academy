# Capacité des labs — ce qui est mesuré, ce qui est estimé, comment passer à l'échelle

Ce document répond à trois questions : pourquoi des labs restaient en vie, que se passe-t-il quand beaucoup
d'apprenants lancent un lab en même temps, et jusqu'où la plateforme peut monter. Chaque chiffre est étiqueté :
**mesuré** (relevé sur de vrais conteneurs), **simulé** (vraies fonctions d'admission, faux Docker) ou **estimé**
(raisonnement, à vérifier avant de s'y engager).

## 1. En bref

- **Aucune machine ne peut faire tourner 1 million de labs en même temps.** Un lab = un Odoo complet (≈ 100 à 220 Mo
  mesurés, jusqu'à 1,2 Go autorisés) et une base PostgreSQL. La plateforme garantit autre chose : elle **ne tombe
  pas** quand la demande dépasse la capacité. Elle admet autant de labs que la mémoire le permet, met les suivants
  en **file d'attente** (rang visible, démarrage automatique), et au-delà d'une file de 200 elle répond « saturé,
  réessayez » au lieu de s'effondrer.
- **Un lab ne reste jamais indéfiniment** : 10 min sans trafic → mise en veille (mémoire libérée, travail conservé) ;
  30 min sans trafic → suppression complète (conteneur, base, rôle) ; 3 h maximum de toute façon.
- **Le nettoyage ne dépend plus des visites** : un gardien tourne toutes les minutes dans l'API et supprime aussi les
  conteneurs et bases « orphelins » (sans session) après 15 min de grâce.
- **Ce qui limitera réellement la croissance** : la mémoire (section 6), puis le nombre de connexions de PostgreSQL
  (section 7, **déjà un plafond d'environ 45 labs avec la configuration actuelle**).

## 2. Cycle de vie d'un lab et garde-fous

| État | Quand | Délai (réglage) | Ressources tenues |
| --- | --- | --- | --- |
| `queued` | plateforme pleine | attente max 15 min (`labs_queue_timeout_minutes`), file max 200 (`labs_queue_max`) | aucune |
| `starting` | place attribuée | max 12 min, sinon échec (`labs_start_timeout_minutes`) ; 2 démarrages à la fois par défaut (`labs_max_parallel_starts`) | conteneur + base en cours de création |
| `running` | prêt | — | conteneur + base |
| `sleeping` | 10 min sans requête HTTP (`labs_hibernate_minutes`) | reprise par l'apprenant, ou suppression à 30 min | base seulement (conteneur arrêté) |
| supprimé | 30 min sans trafic (`labs_idle_minutes`), 3 h au total (`labs_ttl_minutes`), lab préparé jamais ouvert 10 min (`labs_prepared_minutes`) | — | rien |

- **Activité réelle** : Odoo journalise chaque requête HTTP ; le gardien lit ce journal (hors `/websocket`,
  `/longpolling`, `/bus/`). Un onglet laissé ouvert n'entretient donc plus un lab, et un lab utilisé dans un autre
  onglet n'est pas supprimé.
- **Orphelins** : un conteneur `lab_*` ou une base/un rôle `lab_<10 hex>` sans session active est supprimé 15 min après
  sa première observation (`labs_orphan_grace_minutes`). Les modèles `tpl_*` ne sont jamais touchés.
- **Pas de redémarrage automatique** des conteneurs (`restart: no`) : après un redémarrage de Docker, l'API relance
  les labs qui ont une session ; un conteneur sans session ne revient jamais tout seul.
- **Instance libre (bac à sable)** : un Odoo 19 de démonstration (`content/bac-a-sable/instance.yaml`, route
  `/bac-a-sable`), ouvert à tout apprenant connecté. Il passe par la même file, les mêmes places (`labs_max_active`)
  et le même gardien qu'un lab, et compte comme le lab en cours de l'apprenant. Sa fin est fixée **40 min après qu'il
  est prêt** (`sandbox_minutes`) et n'est jamais repoussée : ni la reprise après une veille, ni un passage dans la file
  ne la prolongent. Les règles d'inactivité (veille à 10 min, suppression à 30 min) s'appliquent aussi. Base modèle
  `tpl_bac_a_sable_v19_*` : données de démonstration d'Odoo, société de démonstration placée en Côte d'Ivoire avant
  l'installation des applications (`preparation.py`, l'image ne contient que les localisations enseignées) ; comptes
  de démonstration (`demo`, `portal`) verrouillés par un mot de passe aléatoire. Mesuré le 18/12/2026 en local :
  construction de la base modèle 2 min 12 s (une fois), puis instance prête en ~7 s.
- **Gardien unique** : l'API tourne en 2 processus ; un verrou consultatif PostgreSQL (`pg_try_advisory_lock`) désigne
  celui qui nettoie, pour éviter les doubles suppressions.

## 3. Quand la demande dépasse la capacité

1. Une place libre et moins de démarrages en cours que la limite → démarrage immédiat.
2. Sinon → `queued`. L'apprenant voit « n° X sur Y » et la page se met à jour toute seule (toutes les 5 s).
   La file est servie **dans l'ordre d'arrivée**, aux places libérées, en respectant la limite de démarrages simultanés.
3. File pleine (200) → **503** « Tous les labs sont occupés, réessayez dans quelques minutes ». Le lab préparé
   pendant la lecture du ticket n'entre jamais en file : sans place libre, il n'est simplement pas préparé (réponse
   204, sans erreur visible), pour ne jamais prendre la place d'un apprenant qui attend.
4. Attente de plus de 15 min → la demande expire, avec un message clair.

## 4. Mesures réelles

Relevées le 06/12/2026 sur le poste de développement : machine Docker Colima de **4 Go / 4 vCPU**, image
`academy/odoo-lab:19e` (Odoo 19 Enterprise), lab `contacts-deb-1`.

| Mesure | Résultat | Remarque |
| --- | --- | --- |
| Mémoire d'un lab juste après démarrage | **97 Mio** | |
| Mémoire d'un lab resté 2 h au repos | **137 à 155 Mio** | 4 labs relevés |
| Mémoire après connexion + ouverture du client web | **216 Mio** | un seul relevé, module léger |
| Démarrage d'un lab (modèle déjà construit) | **3 s** | la première construction d'un modèle prend plusieurs minutes |
| Mise en veille | **0,7 s** | 15,2 s avant correction (voir ci-dessous) |
| Reprise d'un lab en veille | **2,3 s** | le travail de l'apprenant est retrouvé intact |
| Connexions PostgreSQL par lab au repos | **2** | davantage en cours d'usage |
| Taille d'une base de lab | **29 à 65 Mo** | modèle `contacts` 29 Mo, `ventes` 55 Mo |
| `max_connections` de PostgreSQL | **100** | valeur par défaut, jamais relevée |

Défaut trouvé pendant ces mesures et corrigé : Odoo était lancé derrière un `sh -c` qui ignorait le signal d'arrêt ;
Docker attendait donc 15 s avant de le tuer. Odoo est maintenant lancé avec `exec` (arrêt propre en moins d'une
seconde), ce qui compte quand le gardien met des dizaines de labs en veille.

Preuve de bout en bout (Docker réel, 16 vérifications) : démarrage, détection de la vraie activité (le `/websocket`
et le bus sont ignorés, une connexion est détectée), mise en veille, reprise avec le travail conservé, arrêt qui
supprime conteneur + base + rôle, arrêt rejoué sans erreur.

**Non mesuré** : la mémoire d'un lab sur un module lourd (Comptabilité, Fabrication) ou pendant la génération de
rapports PDF, le processeur sous charge réelle, des centaines d'apprenants simultanés.

## 5. Simulation de l'admission

`apps/api/scripts/simulate_labs_load.py` exécute les vraies fonctions d'admission (places, file, démarrages limités,
promotion) sur une base en mémoire avec un faux moteur Docker, minute par minute. Elle vérifie les invariants :
jamais plus de places que prévu, jamais plus de démarrages simultanés que la limite, ordre d'arrivée respecté.

```bash
cd apps/api
PYTHONPATH=. uv run python scripts/simulate_labs_load.py 1000 --slots 120 --parallel 8 --queue-max 200
```

Hypothèses : un lab est utilisé 10 à 30 min, un démarrage dure 1 min (la simulation compte en minutes entières :
c'est pessimiste, la mesure réelle est de quelques secondes), les expirations d'attente sont désactivées pour
mesurer l'attente pure.

| Scénario (120 places, 8 démarrages à la fois) | Servis | Refusés | Places max | File max | Attente médiane / p95 | Invariants |
| --- | --- | --- | --- | --- | --- | --- |
| 1 000 demandes en 1 min, file illimitée | 1 000 | 0 | 120 / 120 | 992 | 85 / 162 min | respectés |
| 1 000 demandes étalées sur 60 min, file illimitée | 1 000 | 0 | 120 / 120 | 642 | 70 / 107 min | respectés |
| 1 000 demandes en 1 min, file limitée à 200 | 208 | 792 | 120 / 120 | 200 | 13,5 / 33 min | respectés |
| **200 000 demandes en 1 min**, file limitée à 200 | 208 | 199 792 | 120 / 120 | 200 | 13,5 / 33 min | respectés |

Ce que cela montre :

- Les invariants tiennent, y compris sous une rafale : la capacité n'est jamais dépassée.
- **Avec 2 démarrages à la fois (valeur par défaut), seules 48 places sur 120 se remplissent** : les démarrages
  deviennent le goulot, pas la mémoire. À relever en même temps que le nombre de places (8 suffisent pour remplir 120).
- Une file illimitée donne des attentes absurdes (85 min). C'est pourquoi la file est plafonnée et l'attente limitée
  à 15 min : mieux vaut refuser vite que faire attendre une heure.
- Refuser est la bonne réponse à une rafale : sur 200 000 demandes simultanées, 208 sont servies, 199 792 reçoivent
  « réessayez » et la file ne dépasse jamais 200.

Ce que cela **ne montre pas** : la mémoire et le processeur réels d'Odoo, le comportement de Caddy ou de PostgreSQL
sous charge, ni le débit de l'API HTTP (le temps de calcul de la simulation, 99 s pour 200 000 demandes, n'est pas
une mesure de débit : c'est une base SQLite en mémoire dans un seul processus). Ce n'est pas un test de charge réseau.

## 6. Dimensionnement (estimations)

Formule d'admission : `places = (mémoire de la machine − réserve d'infrastructure) / mémoire réservée par lab`, avec
une réserve de 900 Mo (PostgreSQL + proxy + marge, `labs_infra_memory_mb`). L'API **refuse de surestimer** : au
démarrage elle compare `labs_max_active × labs_memory + réserve` à la mémoire réelle de la machine Docker et écrit
un avertissement si cela ne tient pas (ex. 3 × 1 200 + 900 = 4 500 Mo pour 3 905 Mo disponibles en local → 2 labs sûrs).
Le même état est lisible par un administrateur : `GET /admin/labs/capacity`.

Deux façons de réserver la mémoire, à choisir en connaissance de cause :

| Stratégie | Mémoire comptée par lab | Serveur 64 Go | 1 000 labs simultanés |
| --- | --- | --- | --- |
| **Prudente (actuelle)** : limite Docker de 1 200 Mo | 1 200 Mo | 53 labs | ≈ 19 serveurs |
| **Usage moyen supposé** : 300 Mo (hypothèse, **à mesurer** sur les modules lourds) | 300 Mo | ≈ 215 labs | ≈ 5 serveurs (7 à 8 avec 30 % de marge) |

Avec la stratégie « usage moyen », un lab qui dépasse sa limite est tué par Docker (lui seul, pas le serveur) ; mais si
la somme des limites dépasse la mémoire, c'est le système qui choisit la victime. Ne passer à cette stratégie qu'après
avoir mesuré la mémoire des modules lourds, et en gardant une marge.

« 1 million d'utilisateurs » ne veut pas dire 1 million de labs simultanés. Exemple **purement illustratif** : si
1 % des inscrits sont actifs en même temps et 30 % de ceux-là lancent un lab, cela fait 3 000 labs simultanés, soit
une quinzaine de serveurs de 64 Go en stratégie prudente. Le vrai ratio se lira dans les métriques après le lancement.

## 7. Limites découvertes (à lever avant de monter en charge)

1. **PostgreSQL : `max_connections = 100`** et 2 connexions par lab au repos (davantage en usage) → plafond
   d'environ 45 labs, quelle que soit la mémoire. Au-delà, des labs échouent au démarrage avec « too many clients ».
   Correction : donner à PostgreSQL `max_connections` ≈ 3 × le nombre de places (ex. 400 pour 120 places) et prévoir
   la mémoire correspondante (≈ 10 Mo par connexion, **règle empirique, à vérifier**) ; au-delà d'un serveur, un
   PostgreSQL par serveur de labs. Réglage à faire dans `deploy/labs/docker-compose.yml`
   (`command: ["postgres", "-c", "max_connections=400"]`, et `mem_limit` à relever) ; il demande de redémarrer la
   base des labs.
2. **Machine Docker locale trop petite pour la configuration** : 3 labs × 1 200 Mo + 900 Mo > 3 905 Mo. Baisser
   `ACADEMY_LABS_MAX_ACTIVE` à 2 en local, ou agrandir la VM Colima.
3. **Démarrages simultanés** : 2 par défaut ; à aligner sur le nombre de places et de vCPU (section 5).
4. **Première construction d'un modèle** : plusieurs minutes pour un module jamais lancé sur une version ; pendant ce
   temps les premiers apprenants attendent. À précalculer au déploiement pour les modules proposés.
5. **Disque** : 30 à 70 Mo de base par lab (**mesuré**) → ≈ 65 Go pour 1 000 labs simultanés, plus les modèles.

## 8. Plusieurs serveurs de labs (conception — NON implémentée)

Un seul serveur ne suffit pas au-delà de quelques centaines de labs (section 6). La solution est de répartir les
labs sur plusieurs « nœuds ». **Ce n'est pas livré** : ce code ne peut pas être vérifié sur une seule machine, et un
code de répartition non testé est plus dangereux qu'un plan écrit.

- **Nœud de labs** : une machine avec son Docker, son PostgreSQL, son proxy Caddy et ses modèles `tpl_*`.
- **Plan de contrôle** : l'API actuelle garde les comptes, la file d'attente et le choix du nœud. Elle interroge chaque
  nœud pour connaître sa mémoire libre (la méthode `host_memory_mb()` existe déjà).
- **Données** : une colonne `node` sur `lab_sessions` (migration Alembic) ; un lab en veille reste sur son nœud.
- **Admission** : la file reste unique ; une place = un nœud ayant de la mémoire libre. `capacity_report` additionne
  les nœuds.
- **Adressage** : `<lab>.<nœud>.labs.<domaine>` avec un joker DNS par nœud, ou un proxy d'entrée qui route par nom.
- **Pannes** : si un nœud tombe, ses sessions sont passées en échec avec un message clair ; la file n'y envoie plus rien.
- **Gardien** : un verrou par nœud (le verrou actuel devient `base + numéro du nœud`).
- **Modèles** : construits une fois, copiés sur chaque nœud (dump/restauration).
- **Accès à Docker** : jamais d'API Docker exposée sans TLS mutuel ; un petit agent par nœud est préférable.

À faire seulement quand un seul serveur est saturé de façon répétée dans les métriques.

## 9. Exploitation

- `GET /admin/labs/capacity` (administrateur ou formateur) : labs en marche, en démarrage, en veille, en file,
  places max, mémoire réservée et mémoire de la machine, `fits` et `safe_slots`.
- Journal de l'API : avertissement au démarrage si la configuration ne tient pas en mémoire ; avertissement
  « Ressources de lab orphelines supprimées : … » chaque fois que le gardien retire des orphelins (c'est une
  anomalie : un orphelin signale un arrêt qui a échoué ou un plantage) ; erreur si une étape du nettoyage échoue.
  Le résumé de routine (« Nettoyage des labs : mises en veille, arrêts, promotions ») est de niveau INFO : il
  n'apparaît que si la journalisation de l'API est réglée sur INFO, ce qui n'est pas le cas par défaut.
- Surveiller : taille de la file, taux de refus 503, mémoire de la machine, connexions PostgreSQL.

## 10. Ce qui n'est pas prouvé

- La mémoire des labs lourds et le processeur sous usage réel (section 4).
- Le comportement avec plusieurs centaines de labs réels sur une même machine (aucune machine de ce type n'a servi).
- Les 1 000 clonages de bases simultanés sur PostgreSQL.
- Toute la section 8 (conception seulement).
