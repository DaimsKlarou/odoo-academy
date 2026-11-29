# Vision et programme

## Objectif

Amener un apprenant du niveau débutant au rôle de **responsable des systèmes d'information Odoo**, capable
de mener seul un projet complet : cadrage, périmètre, paramétrage, développement sur mesure, hébergement,
supervision, sécurité et mise en production.

À la fin du parcours, l'apprenant est à la fois :
- un **développeur Odoo confirmé** ;
- un **informaticien complet**, qui maîtrise les technologies sur lesquelles repose Odoo (Python, HTTP et API,
  ORM, PostgreSQL, Linux, Docker, Kubernetes) au-delà de leur seul usage dans Odoo ;
- un **conseiller lucide**, qui connaît les enjeux et les limites d'Odoo et sait proposer au client la meilleure
  solution, même quand ce n'est pas du développement.

## Documents produit

- [Mécaniques : grades, entretiens, tickets, carte des clients, vitrine](produit/mecaniques.md)
- [Notifications, objectif quotidien de 30 min et progression réelle](produit/notifications-progression.md)
- [Parcours Fondations techniques](../content/00-fondations/README.md)
- [Programme des 13 modules fonctionnels (un lab appartient à un seul module)](programme/modules-fonctionnels.md)
- [Orientation et versions d'Odoo 17, 18 et 19 (questionnaire, parcours, labs par version)](produit/orientation.md)

## Principes

- **Tout dans l'application** : instance Odoo réelle par apprenant, terminal web, éditeur de code, client HTTP,
  console navigateur relayée, faux services tiers.
- **Apprendre en faisant** : les QCM ne servent qu'à vérifier les notions ; la progression se fait par des
  configurations réelles, du code, des pannes à corriger et des tickets client.
- **Correction automatique** : vérification de la base Odoo en JSON-RPC, scénarios métier rejoués, tests Odoo
  et JS (Hoot), lint, état de l'infrastructure ; grille mentor ou IA pour les livrables écrits.
- **Arbre de compétences** : chaque exercice validé débloque les suivants ; XP, badges, certifications par palier.

## Carrière en 7 grades

La progression suit une carrière : Stagiaire Odoo → Consultant fonctionnel junior → Développeur Odoo junior →
Consultant-développeur confirmé → Expert technique → Ingénieur DevOps Odoo → Responsable SI / architecte Odoo.
Chaque grade s'obtient par l'XP gagnée sur du travail validé **et** un entretien d'embauche, et donne un
certificat vérifiable. Détails dans [mecaniques.md](produit/mecaniques.md).

## Fondations techniques (en parallèle des paliers)

| Parcours | Contenu |
|---|---|
| F1. Architecture d'Odoo | Serveur, modules et registre, couche HTTP, workers, crons, bus, multi-base |
| F2. Python | Le langage en profondeur (GIL, MRO, décorateurs, générateurs, tests, performance) et son usage dans Odoo |
| F3. HTTP et conception d'API | REST, sécurité, OpenAPI, API d'Odoo (JSON-2), concevoir une API au-dessus d'Odoo |
| F4. ORM | Recordsets, prefetch, problème N+1, écritures en lot, SQL brut sûr, mesure des performances |
| F5. PostgreSQL | Transactions et MVCC, index, `EXPLAIN ANALYZE`, entretien, sauvegardes et reprise |
| F6. Enjeux et limites d'Odoo | Coût du sur-mesure, limites techniques, intégrer ou remplacer, conseiller et savoir dire non |

## Paliers

| Palier | Contenu |
|---|---|
| 0. Fondamentaux | Navigation, utilisateurs et droits, multi-société, paramètres, import/export |
| 1. Modules fonctionnels | CRM/Ventes, Achats, Inventaire, Facturation/Comptabilité (SYSCOHADA), Fabrication, Projet, Point de vente, RH/Paie, Site web/eCommerce, Helpdesk, Documents/Signature |
| 2. Flux de bout en bout | Order-to-Cash, Procure-to-Pay, Plan-to-Produce, Record-to-Report |
| 3. Développement | ORM, vues, sécurité, rapports QWeb, crons, migrations, tests, performance ; **contrôleurs HTTP** ; **API et intégrations** (JSON-2, XML/JSON-RPC hérités, appels sortants) ; **JavaScript OWL** (composants, services, registres, patchs, tests Hoot) |
| 4. Débogage | Tracebacks, logs, configurations cassées, droits bloquants, données incohérentes |
| 5. Données et KPI | Statistique descriptive et probabilités appliquées ; besoins par métier (DAF/comptable, commercial, stock, achats, RH) ; tableaux de bord Odoo et SQL |
| 6. Infra et DevOps | Linux, Docker, PostgreSQL, Nginx/TLS, Kubernetes/Helm, CI/CD, supervision, sécurité |
| 7. Pilotage de projet SI | Cadrage, ateliers, analyse d'écarts, planning, recette, conduite du changement, go-live, hypercare |
| 8. Projet final | Client fictif complet, de bout en bout, avec incidents injectés |

## Mises en situation : tickets client

Chaque cas pratique se présente comme une vraie demande de support : un ticket formulé par le client,
un lab qui reproduit son environnement, et un livrable en trois parties (correctif, explication au client,
test anti-régression). La correction vérifie aussi le parcours avec les droits d'un utilisateur métier.

## Phases

1. **MVP** : comptes, moteur de parcours, labs Odoo (Docker), terminal, éditeur, correcteurs ; palier 0 et
   parcours Order-to-Cash (avec un contrôleur, un appel API, un widget OWL et 3 tickets client).
2. Paliers 1 à 5, back-office formateur, passage à Kubernetes.
3. Labs DevOps imbriqués, supervision, sécurité, projet final, certification.

## Contenus sources

Le programme de statistiques s'appuie sur des ouvrages de référence utilisés comme guide, **sans reproduction
de leur texte**. Le cas « tableau de bord comptable » est reconstruit avec une société et des données fictives :
aucune donnée client réelle dans le contenu.
