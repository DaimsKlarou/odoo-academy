# F6. Enjeux et limites d'Odoo

**Objectif** : conseiller un client avec honnêteté et recul : savoir quand Odoo est la bonne réponse,
quand il faut l'adapter, et quand il ne l'est pas.
**Durée indicative** : 10 h · **Compétence** : Pilotage de projet

## Modules

### 1. Le modèle d'Odoo
- Odoo Online, Odoo.sh, hébergement propre : ce que chacun permet (modules sur mesure, accès serveur).
- Community ou Enterprise : fonctionnalités, licences, conséquences pour un projet.
- Cycle des versions et durée de support ; ce que cela implique pour un client sur plusieurs années.

### 2. Le coût du sur-mesure
- Chaque développement doit être maintenu à chaque montée de version : estimer ce coût dès le cadrage.
- Configuration avant développement ; modules de la communauté (OCA) : avantages, risques, qualité variable.
- **Exercice** : classer 15 demandes client en « standard », « configuration », « module existant »,
  « développement », et estimer le coût de maintenance sur 3 ans.

### 3. Limites techniques
- Volumes : ce qui devient lent et pourquoi (millions de lignes de mouvements, `mail_message`, rapports).
- Temps réel, calculs lourds, très forte concurrence : où Odoo atteint ses limites et les contournements
  (traitement asynchrone, base de lecture, service externe).
- Localisations : couverture fiscale réelle (dont SYSCOHADA), écarts à combler.

### 4. Intégrer plutôt que remplacer
- Odoo au milieu d'un système d'information existant : paie locale, logiciel métier, entrepôt de données, BI.
- Choisir entre intégrer (API, fichiers, middleware) et tout migrer dans Odoo.

### 5. Montées de version
- Préparer une migration : inventaire du sur-mesure, scripts de migration, outils (OpenUpgrade, service
  d'Odoo S.A.), tests, base de recette.

### 6. Dire non, proposer mieux
- Reformuler un besoin, proposer une alternative standard, assumer un refus argumenté.
- **Mise en situation** : un client exige une fonctionnalité qui casserait la montée de version ; l'apprenant
  rédige sa réponse et la défend face au « client » (évaluée sur grille).

## Ticket client
« Nous voulons que chaque devis soit recalculé en temps réel selon le cours des matières premières, mis à
jour toutes les secondes. »
L'apprenant doit analyser la faisabilité, identifier les limites (charge, verrous, coût), proposer une
architecture réaliste (mise à jour périodique, cache, validation du prix à la confirmation) et la présenter.
