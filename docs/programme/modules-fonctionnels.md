# Programme des modules fonctionnels

Les 14 modules natifs d'Odoo les plus utilisés en entreprise. Chaque module est un parcours autonome, en
trois niveaux, avec ses propres cours et ses propres labs.

## Règles

1. **Un lab appartient à un seul module.** Un lab de comptabilité n'apparaît jamais dans le module CRM.
   Un lab peut traverser d'autres modules (une vente crée une facture), mais il évalue la compétence de
   **son** module.
2. **Un module s'ouvre quand ses prérequis sont validés au niveau débutant** (colonne « Prérequis »).
3. **Le niveau débutant couvre le module de bout en bout et « dans tous les sens »** :
   - configuration initiale (paramètres, données de base) ;
   - flux nominal complet ;
   - **flux inverses** : annulation, retour, avoir, remboursement, correction d'erreur ;
   - cas limites (quantités partielles, dates, devises, unités) ;
   - liens avec les autres modules (ce qui se passe « ailleurs » quand on valide ici) ;
   - rapports et analyse ;
   - droits des utilisateurs (qui peut faire quoi).
4. Le niveau **intermédiaire** traite les configurations avancées et les tickets clients réels ; le niveau
   **avancé** les cas complexes, la performance, l'automatisation et les limites du module.
5. Identifiant d'un lab : `<module>-<niveau>-<n>` (ex. `ventes-deb-1`), dossier `content/labs/<identifiant>/`.

## Ordre et prérequis

| # | Module | Applications Odoo | Prérequis | Édition |
|---|---|---|---|---|
| 1 | Contacts | `contacts` | — | Community |
| 2 | CRM | `crm` | Contacts | Community |
| 3 | Ventes | `sale_management` | Contacts | Community |
| 4 | Achats | `purchase` | Contacts | Community |
| 5 | Inventaire | `stock` | Ventes, Achats | Community |
| 6 | Fabrication | `mrp` | Inventaire | Community |
| 7 | Comptabilité | `account_accountant` | Ventes, Achats | **Enterprise** |
| 8 | Employés | `hr` | Contacts | Community |
| 9 | Congés | `hr_holidays` | Employés | Community |
| 10 | Présence | `hr_attendance` | Employés | Community |
| 11 | Recrutement | `hr_recruitment` | Employés | Community |
| 12 | Paie | `hr_payroll` | Employés, Congés, Présence, Comptabilité | **Enterprise** |
| 13 | Site Web | `website`, `website_sale` | Ventes, Inventaire | Community |
| 14 | Point de vente | `point_of_sale` | Ventes, Inventaire | Community |

---

## 1. Contacts
- **Débutant** : sociétés et personnes, adresses de facturation et de livraison, étiquettes, pays et devises,
  fusion des doublons, archivage (et pourquoi on ne supprime pas), import CSV, droits.
- **Intermédiaire** : contacts multi-sociétés, comptes bancaires, conditions de paiement par défaut, positions fiscales.
- **Avancé** : qualité des données, déduplication à grande échelle, import par identifiants externes.
- **Labs** : `contacts-deb-1` Organiser le carnet d'adresses d'un distributeur (doublons, adresses, import) ·
  `contacts-int-1` Ticket : « les factures partent à la mauvaise adresse ».

## 2. CRM
- **Débutant** : pistes et opportunités, pipeline et étapes, activités, équipes commerciales, conversion
  piste → opportunité → devis, opportunité perdue et réactivée, rapports du pipeline, droits.
- **Intermédiaire** : attribution automatique, scoring prédictif, formulaires web, e-mails entrants.
- **Avancé** : prévisions, mesure de la performance commerciale, automatisations.
- **Labs** : `crm-deb-1` Monter le pipeline d'une PME et suivre une opportunité jusqu'au devis.

## 3. Ventes
- **Débutant** : produits et listes de prix, devis → bon de commande → facture, acompte, **annulation, avoir,
  retour**, commande partiellement facturée, remises, conditions de paiement, rapports, droits des vendeurs.
- **Intermédiaire** : règles de prix, variantes, signature et paiement en ligne, abonnements de base,
  promotions, coupons et fidélité, crédit client et validation des remises, analyse des ventes et clients
  dormants,
  **ticket « la nouvelle commerciale ne voit pas les Ventes »** (droits au moindre privilège).
- **Avancé** : marges, politiques de facturation, multi-devises, performance des listes de prix.
- **Labs** : `ventes-deb-1` Cycle de vente complet et ses flux inverses · `ventes-int-1` Ticket : droits de
  la commerciale Aya.

## 4. Achats
- **Débutant** : fournisseurs et prix d'achat, demande de prix → commande → réception → facture fournisseur,
  **réception partielle, retour fournisseur, avoir**, contrôle à trois voies, rapports, droits.
- **Intermédiaire** : conventions d'achat, réapprovisionnement automatique, appels d'offres.
- **Avancé** : analyse fournisseurs, délais, coûts complets.
- **Labs** : `achats-deb-1` Approvisionner un magasin, de la demande de prix à la facture.

## 5. Inventaire
- **Débutant** : entrepôts et emplacements, opérations (réceptions, livraisons, transferts), **retours**,
  inventaire physique et ajustements, unités de mesure et conditionnements, lots et numéros de série,
  valorisation (lien avec la comptabilité), rapports, droits.
- **Intermédiaire** : routes (MTO, réception en 2 ou 3 étapes, livraison en 2 ou 3 étapes), règles de stock
  minimum, multi-entrepôts, rangement, emplacements mobiles (véhicules de vente et de livraison), matériel
  confié aux clients (numéros de série, entretien).
- **Avancé** : traçabilité, dropshipping, performance des mouvements de stock.
- **Labs** : `inventaire-deb-1` Organiser un entrepôt et traiter réceptions, livraisons et retours.

## 6. Fabrication
- **Débutant** : nomenclatures, ordres de fabrication, consommation et production, **rebuts, annulation,
  démontage**, postes de travail, coût de revient, rapports, droits.
- **Intermédiaire** : gammes opératoires, sous-traitance, MTO de fabrication, variantes de nomenclature.
- **Avancé** : planification, capacité, analyse des coûts.
- **Labs** : `fabrication-deb-1` Produire un article fini à partir de ses composants.

## 7. Comptabilité (Enterprise)
- **Débutant** : plan comptable **SYSCOHADA**, journaux, taxes, factures et avoirs clients et fournisseurs,
  paiements, **lettrage et rapprochement bancaire**, **annulation et extourne d'écritures**, états financiers,
  droits du comptable.
- **Intermédiaire** : clôture mensuelle, immobilisations, multi-devises, relevés bancaires, comptabilité
  analytique et rentabilité (par équipement, zone ou commercial).
- **Avancé** : clôture annuelle, consolidation multi-sociétés, tableaux de bord du DAF (lien avec le palier
  Données et KPI).
- **Labs** : `compta-deb-1` Tenir la comptabilité d'un mois : factures, paiements, rapprochement.

## 8. Employés
- **Débutant** : fiches employés, départements, postes, managers, organigramme, contrats, documents,
  départ d'un employé, droits RH.
- **Intermédiaire** : compétences, évaluations, plans d'intégration.
- **Labs** : `employes-deb-1` Structurer les ressources humaines d'une PME.

## 9. Congés
- **Débutant** : types de congés, allocations, demandes et validations, **refus et annulation**, jours fériés,
  rapports, droits du manager.
- **Intermédiaire** : accumulation automatique, politiques par type de contrat.
- **Labs** : `conges-deb-1` Mettre en place la gestion des congés d'une équipe.

## 10. Présence
- **Débutant** : pointage (kiosque, application), heures travaillées, heures supplémentaires,
  **correction d'un pointage oublié**, rapports, droits.
- **Labs** : `presence-deb-1` Suivre les présences d'un atelier.

## 11. Recrutement
- **Débutant** : postes ouverts, candidatures, étapes, entretiens, **refus**, offre, embauche (création de
  l'employé), rapports, droits.
- **Labs** : `recrutement-deb-1` Recruter un comptable, de l'annonce à l'embauche.

## 12. Paie (Enterprise)
- **Débutant** : structures salariales, règles, bulletins de paie, lots, **correction et annulation d'un
  bulletin**, écritures comptables de paie, lien avec congés et présences, droits.
- **Intermédiaire** : règles de calcul personnalisées, adaptation au contexte local (cotisations).
- **Avancé** : limites de la paie Odoo face aux obligations locales, intégration avec un logiciel de paie existant.
- **Labs** : `paie-deb-1` Produire la paie mensuelle d'une petite équipe.

## 13. Site Web
- **Débutant** : création des pages, menus, thème, formulaires de contact, boutique en ligne (produits,
  panier, paiement de test), **commande annulée et remboursée**, lien avec Ventes et Inventaire, droits.
- **Intermédiaire** : référencement, multi-sites, blog, promotions.
- **Labs** : `siteweb-deb-1` Mettre en ligne la boutique d'un artisan.

## 14. Point de vente
- **Débutant** : mise en service d'une caisse, sessions (ouverture, fond de caisse, clôture, écarts), articles et
  prix à la caisse, modes de paiement (espèces, carte, Mobile Money saisi à la main, compte client), clients,
  factures, **retours et remboursements**.
- **Intermédiaire** : stock et caisse (emplacement de sortie, caisse mobile dans un véhicule, réassort),
  promotions, fidélité, coupons et cartes cadeaux, caisse mobile et fonctionnement hors ligne, matériel.
- **Avancé** : caissiers et droits, comptabilisation à la clôture, analyse, plusieurs caisses et sociétés.
- **Labs** : `pos-deb-1` Mettre en service la caisse d'une boutique, de l'ouverture à la clôture.

---

## Applications hors programme

Odoo 19 propose d'autres applications que ces 14 modules (collaboration, commerce de détail, services, marketing,
production avancée, RH complémentaires, finance et pilotage, outils). Elles ne sont pas approfondies, mais les
apprenants les découvrent dans **Cours → « Les autres applications Odoo »** (`/academie/apercu`) : un résumé par
application, son édition (Community ou Enterprise), le lien avec les modules du programme et la page de la
documentation officielle.

- **Source unique** : `content/apercu/applications-hors-formation.yaml`. Les noms et les éditions viennent des
  manifestes et des traductions d'Odoo 19, les liens de la documentation officielle 19.0.
- **Vérification en pratique** : la page renvoie vers Runbot (https://runbot.odoo.com, ligne « 19.0 » puis
  « Enterprise Run ») et rappelle ses limites : instance temporaire, branche de développement, serveur public où
  l'on ne saisit jamais de données réelles.
- **Maintenance** : quand un module entre dans le programme, le retirer des familles du fichier et l'ajouter à
  `couvertes`. `tests/test_academie.py` refuse les doublons, une application à la fois « couverte » et « hors
  programme », et des chiffres d'introduction qui ne correspondent plus au contenu.

## Données des labs

Toutes les entreprises, personnes et chiffres des labs sont **fictifs**. Les montants sont en francs CFA (XOF),
la localisation comptable est SYSCOHADA (Côte d'Ivoire). Aucune donnée réelle de client.
