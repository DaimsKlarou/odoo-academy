# Module 6.x — Héberger et mettre en production une application Odoo

**Palier** : 6 (Infra et DevOps) · **Prérequis** : Linux de base, Docker, Git, palier 3 (développement)
**Durée indicative** : 25 h (cours, labs, cas pratiques)

## Objectifs

À la fin du module, l'apprenant sait :
- choisir un hébergement adapté à un projet Odoo et justifier ce choix devant un client (coût, risques, exploitation) ;
- installer et durcir un serveur ;
- mettre en place un pipeline CI/CD qui teste, construit et déploie un module Odoo sans casser la production ;
- mettre à jour une base de production en sécurité : sauvegarde, migration, retour arrière.

## Leçons

### 1. Choisir un hébergement
- Les besoins d'Odoo : processus long, workers, crons, longpolling/websocket, PostgreSQL, filestore, sauvegardes.
- **Pourquoi Odoo ne tourne pas sur Vercel** (fonctions serverless courtes, sans état, sans disque persistant),
  et ce que Vercel fait très bien (fronts Next.js, sites, PWA).
- Panorama : Odoo Online, Odoo.sh, VPS + Docker, Kubernetes managé, sur site. Pour chaque option : coût, effort, limites.
- Offres gratuites et leurs pièges : capacité, récupération des machines inactives, absence de SLA, conditions d'usage.
- **Exercice** : rédiger une recommandation d'hébergement pour trois clients fictifs (TPE, PME multi-sites, groupe).

### 2. Installer et durcir un serveur
- Création d'une VM cloud, clés SSH, utilisateur de déploiement, `sshd` durci, fail2ban, mises à jour automatiques.
- Pare-feu à deux niveaux : celui du cloud (Security List, Security Group) et celui du système (iptables/ufw).
- Docker et Compose, limites de journaux, architecture ARM ou x86.
- **Cas d'étude** : le script `deploy/oracle/bootstrap.sh` de cette plateforme, ligne par ligne.
- **Lab** : durcir une VM volontairement mal configurée (root autorisé, mot de passe SSH, port PostgreSQL ouvert).
  Correction : scan automatisé de la VM.

### 3. Pipeline Odoo.sh
- Branches de développement, staging et production ; builds ; tests ; bases de préproduction copiées de la prod.
- Bonnes pratiques : tests obligatoires, modules dans des dépôts séparés (sous-modules), données de démo.
- **Exercice** : choisir la stratégie de branches d'un projet et justifier.

### 4. Pipeline Odoo maison (GitHub Actions ou GitLab CI)
- Étapes : lint (pre-commit, pylint-odoo) → tests (`odoo -d test -i mon_module --test-enable --stop-after-init`
  avec un service PostgreSQL) → construction de l'image → registre → déploiement (Compose via SSH, ou Helm).
- Secrets du pipeline, environnements protégés, validation manuelle avant la production.
- **Cas d'étude** : le pipeline de cette plateforme (front Vercel, API sur la VM Oracle).
- **Lab** : un Gitea et un runner sont fournis dans le lab ; l'apprenant écrit le pipeline d'un module Odoo
  jusqu'au déploiement sur un Odoo de « production » du lab.

### 5. Mettre à jour la production sans risque
- Sauvegarde avant déploiement (base + filestore), vérification de la sauvegarde.
- Mise à jour des modules (`-u`), scripts de migration (`migrations/<version>/pre|post-*.py`), champs renommés.
- Fenêtre de maintenance, mode maintenance, blue/green, retour arrière (image précédente + restauration).
- **Lab** : une mise à jour qui plante à mi-chemin sur une copie de « prod » ; il faut revenir en arrière, corriger la migration et redéployer.

### 6. Secrets et environnements
- `.env`, coffre de secrets, rotation, ce qui ne doit jamais entrer dans Git (règles 19, 22 et 23 du référentiel sécurité).
- **Lab** : un secret a fuité dans l'historique d'un dépôt ; il faut le trouver, le révoquer, le remplacer et purger le pipeline.

## Tickets client (mises en situation)

1. « Depuis la mise en production d'hier, les factures ne partent plus par e-mail. » Le cron est bloqué par un worker
   mal dimensionné après le déploiement.
2. « Le pipeline est vert mais le module n'est pas à jour en production. » L'image a été construite mais le module
   n'a pas été mis à jour (`-u` oublié).
3. « Notre site est lent depuis qu'on est passés sur le nouveau serveur. » `workers = 0` et pas de reverse proxy pour le longpolling.

## Évaluation

- QCM de notions (20 %).
- Labs corrigés automatiquement : état du serveur, pipeline qui passe, production à jour, sauvegarde restaurable (50 %).
- Dossier de recommandation d'hébergement et rapport de mise en production, notés sur grille (30 %).
