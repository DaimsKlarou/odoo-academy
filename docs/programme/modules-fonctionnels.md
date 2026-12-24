# Programme des modules fonctionnels

Les 14 modules natifs d'Odoo les plus utilisés en entreprise, plus « Ventes 2 », qui prolonge les Ventes par les
avances et les commissions. Chaque module est un parcours autonome, en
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

6. **Chaque chapitre a une cible** (`cible:`), le grade auquel il s'adresse :

   | Cible | Grade | Ce qu'on y apprend |
   |---|---|---|
   | `Stg` | Stagiaire | Assister : lire un écran, retrouver un document, saisir, répondre au client |
   | `Jr` | Consultant junior | Configurer l'élémentaire, jamais les droits d'accès |
   | `Dev` | Développeur junior | Étendre par du code |
   | `Conf` | Consultant-développeur confirmé | Droits, contrôles, cas complexes, arbitrages |
   | `Exp` | Expert technique | Performance, intégrations, architecture |
   | `DevOps` | Ingénieur DevOps | Exploitation |
   | `RSI` | Responsable SI | Cadrage, gouvernance, indicateurs |

   L'apprenant voit les chapitres de son grade et du suivant, dans l'ordre (cible, puis `ordre`). Les autres sont
   annoncés par leur nombre et leur grade, sans titre. Un module est validé quand les chapitres **à sa portée** le
   sont : aucun passage de grade ne dépend d'un chapitre trop avancé. Au plus 8 chapitres par cible et par module.
7. Un lab porte aussi une cible. Il s'ouvre quand les chapitres du module jusqu'à cette cible sont validés, ou
   après le test de niveau.

## Ordre et prérequis

| # | Module | Applications Odoo | Prérequis | Édition |
|---|---|---|---|---|
| 1 | Contacts | `contacts` | — | Community |
| 2 | CRM | `crm` | Contacts | Community |
| 3 | Ventes | `sale_management` | Contacts | Community |
| 3 bis | Ventes 2 : avances et commissions | `sale_management`, `accountant`, `sale_commission` | Ventes | **Enterprise** |
| 4 | Achats | `purchase` | Contacts | Community |
| 5 | Inventaire | `stock` | Ventes, Achats | Community |
| 6 | Fabrication | `mrp` | Inventaire | Community |
| 6 bis | Fabrication 2 : piloter une usine | `mrp`, `mrp_account`, `mrp_subcontracting`, `mrp_workorder`, `mrp_mps` | Fabrication | Community, plusieurs chapitres **Enterprise** |
| 6 ter | Qualité | `quality_control`, `quality_mrp_workorder` | Fabrication | **Enterprise** |
| 6 quater | Maintenance | `maintenance`, `mrp_maintenance` | Fabrication | Community, blocage d'un poste **Enterprise** |
| 6 quinquies | Planification | `planning` | Employés | **Enterprise** |
| 6 sexies | Cycle de vie des produits (PLM) | `mrp_plm` | Fabrication | **Enterprise** |
| 7 | Comptabilité | `account_accountant` | Ventes, Achats | **Enterprise** |
| 8 | Employés | `hr` | Contacts | Community |
| 9 | Congés | `hr_holidays` | Employés | Community |
| 10 | Présence | `hr_attendance` | Employés | Community |
| 11 | Recrutement | `hr_recruitment` | Employés | Community |
| 12 | Paie | `hr_payroll` | Employés, Congés, Présence, Comptabilité | **Enterprise** |
| 13 | Site Web | `website`, `website_sale` | Ventes, Inventaire | Community |
| 14 | Point de vente | `point_of_sale` | Ventes, Inventaire | Community |
| 15 | Données et tableaux de bord | `sale_management`, `accountant`, `data_cleaning`, `spreadsheet_dashboard` | Contacts, Ventes | Community, deux chapitres **Enterprise** |
| 16 | Abonnements | `sale_subscription`, `accountant` | Ventes | **Enterprise** |
| 17 | Assurance : contrats et sinistres | `accountant`, `sale_subscription`, application sur mesure (`profil: assurance`) | Abonnements, Comptabilité | **Enterprise**, filière facultative |
| 18 | Logistique et distribution | `stock`, `stock_delivery`, `stock_picking_batch`, `stock_fleet`, `stock_barcode` | Inventaire | Community, code-barres **Enterprise**, filière |
| 19 | Transport maritime et transit | `purchase`, `stock_landed_costs`, `accountant`, application sur mesure (`profil: transit`) | Inventaire, Comptabilité | **Enterprise**, filière |

---

## 1. Contacts
- **Débutant** : sociétés et personnes, adresses de facturation et de livraison, étiquettes, pays et devises,
  fusion des doublons, archivage (et pourquoi on ne supprime pas), import CSV, droits.
- **Intermédiaire** : contacts multi-sociétés, comptes bancaires, conditions de paiement par défaut, positions fiscales.
- **Avancé** : qualité des données, déduplication à grande échelle, import par identifiants externes.
- **Labs** : `contacts-deb-1` Organiser le carnet d'adresses d'un distributeur (doublons, adresses, import) ·
  `contacts-int-1` Ticket : « les factures partent à la mauvaise adresse ».
- **Découpage** (11 chapitres) : Stagiaire 5 (01 à 05), Junior 2 (06 conditions et prix, 07 comptes bancaires), Confirmé 3
  (08 dédoublonnage, 09 droits, 10 reprise de fichier), Responsable SI 1 (11 données personnelles).

## 2. CRM
- **Débutant** : pistes et opportunités, pipeline et étapes, activités, équipes commerciales, conversion
  piste → opportunité → devis, opportunité perdue et réactivée, rapports du pipeline, droits.
- **Intermédiaire** : attribution automatique, scoring prédictif, formulaires web, e-mails entrants.
- **Avancé** : prévisions, mesure de la performance commerciale, automatisations.
- **Labs** : `crm-deb-1` Monter le pipeline d'une PME et suivre une opportunité jusqu'au devis.
- **Découpage** (11 chapitres) : Stagiaire 3 (01, 04, 05), Junior 4 (02, 03, 06 configuration, 07 pistes entrantes),
  Confirmé 3 (08 attribution, 09 prévisions, 10 droits), Responsable SI 1 (11 revue de pipeline).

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

- **Découpage** : Stagiaire 3 chapitres (01, 04, 05), Junior 7 (12 mise en service, 02, 03, 06, 07, 09, 13 signature en ligne),
  Confirmé 6 (08, 10, 11, 14 ristournes, 15 consignation, 16 export).

## 3 bis. Ventes 2 : avances et commissions (Enterprise)
Module `ventes-avances`, 17 chapitres, Odoo 19 uniquement.
- **Stagiaire** : enregistrer une avance sans commande, répondre à « où est mon avance ? », distinguer avoir et
  remboursement, lire un relevé de commission.
- **Junior** : compte en suspens, imputer une avance, facture d'acompte, rembourser ; créer un plan de commission,
  choisir la base et la période.
- **Développeur** : état des avances et compte dédié, commission sur les montants encaissés.
- **Confirmé** : suivre les avances ouvertes, les présenter au bilan (4191), contrôler et payer les commissions,
  apporteurs d'affaires et revendeurs.
- **Responsable SI** : gouverner les commissions (règles écrites, litiges, comportements).
- **Labs** : `ventes-avances-deb-1` Au guichet (Stg) · `ventes-avances-deb-2` Avances, acomptes et remboursements (Jr) ·
  `ventes-avances-deb-3` Commissions de trois vendeurs (Jr) · `ventes-avances-int-1` Assainir et préparer la clôture
  (Conf) · `ventes-avances-int-2` Commission sur les encaissements, lab de code (Dev).

## 4. Achats
- **Débutant** : fournisseurs et prix d'achat, demande de prix → commande → réception → facture fournisseur,
  **réception partielle, retour fournisseur, avoir**, contrôle à trois voies, rapports, droits.
- **Intermédiaire** : conventions d'achat, réapprovisionnement automatique, appels d'offres.
- **Avancé** : analyse fournisseurs, délais, coûts complets.
- **Labs** : `achats-deb-1` Approvisionner un magasin, de la demande de prix à la facture.
- **Découpage** (14 chapitres) : Stagiaire 2 (01, 09 retards), Junior 8 (02 à 07, 10 accords-cadres, 11 acomptes versés),
  Confirmé 3 (08, 12 évaluation, 13 approbations), Expert 1 (14 échanges électroniques).
- **Lab ajouté** : `achats-deb-2` Accord-cadre, acompte et avoir chez un négociant de cacao (Jr).

## 5. Inventaire
- **Débutant** : entrepôts et emplacements, opérations (réceptions, livraisons, transferts), **retours**,
  inventaire physique et ajustements, unités de mesure et conditionnements, lots et numéros de série,
  valorisation (lien avec la comptabilité), rapports, droits.
- **Intermédiaire** : routes (MTO, réception en 2 ou 3 étapes, livraison en 2 ou 3 étapes), règles de stock
  minimum, multi-entrepôts, rangement, emplacements mobiles (véhicules de vente et de livraison), matériel
  confié aux clients (numéros de série, entretien).
- **Avancé** : traçabilité, dropshipping, performance des mouvements de stock.
- **Labs** : `inventaire-deb-1` Organiser un entrepôt et traiter réceptions, livraisons et retours.
- **Découpage** (12 chapitres) : Stagiaire 2 (11 expédier, 12 recevoir un retour), Junior 6 (01 à 06), Confirmé 4 (07 à 10).

## 6. Fabrication
- **Débutant** : nomenclatures, ordres de fabrication, consommation et production, **rebuts, annulation,
  démontage**, postes de travail, coût de revient, rapports, droits.
- **Intermédiaire** : gammes opératoires, sous-traitance, MTO de fabrication, variantes de nomenclature.
- **Avancé** : planification, capacité, analyse des coûts.
- **Labs** : `fabrication-deb-1` Produire un article fini à partir de ses composants. `fabrication-deb-2` Déclarer
  une journée d'atelier, avec de la casse et une panne (Stg). `fabrication-deb-3` Une ébénisterie, de la nomenclature à la commande (Jr).
- **Découpage** : 9 chapitres (2 Stg, 7 Jr). La suite est dans « Fabrication 2 », pour respecter la limite de 8 chapitres par
  niveau et par module.

## 6 bis. Fabrication 2 : piloter une usine
- **Junior** : sous-produits et part du coût, calendriers d'atelier, sous-traitance.
- **Confirmé** : temps réel et main-d'œuvre, plan de charge des machines, charge des employés, plan directeur, qualité et
  maintenance dans l'ordre, rendement et coproduits, taux de rendement global, coût réel et écarts.
- **Développeur, expert, RSI** : module « plan de charge », rendement attendu (non natifs), remontée des temps des machines,
  stratégie de production et indicateurs.
- **Labs** : `usine-deb-1` (cacao), `usine-int-1` (la semaine ne passe pas), `usine-int-2` (coût de revient doublé),
  `usine-int-3` (rappel d'un lot), `usine-int-4` (lab de code : plan de charge).
- **À faire valider** : temps de travail (juriste ou paie), répartition des coûts (expert-comptable).

## 6 ter. Qualité (Enterprise)
Contrôler et signaler (Stg), points de contrôle et fréquences (Jr), alertes et actions correctives (Conf), statistiques (RSI).
Lab `qualite-deb-1` : embouteillage d'eau. Un contrôle échoué ne bloque pas le lot : la quarantaine se place hors de `Stock`.

## 6 quater. Maintenance
Déclarer une panne (Stg), équipements et préventif (Jr), temps entre pannes et coût (Conf). Lab `maintenance-deb-1` :
boulangerie industrielle.

## 6 quinquies. Planification (Enterprise)
Lire son planning (Stg), rôles, modèles et horaires (Jr), affecter selon le contrat (Conf). Lab `planification-deb-1` :
société de sécurité.

## 6 sexies. Cycle de vie des produits (PLM, Enterprise)
Versions et ordres de modification, validations et documents (Conf). Lab `plm-deb-1` : fabricant de meubles (cible confirmé).

Ces modules sont une spécialisation : aucun entretien de grade ne les exige.

## 7. Comptabilité (Enterprise)
- **Débutant** : plan comptable **SYSCOHADA**, journaux, taxes, factures et avoirs clients et fournisseurs,
  paiements, **lettrage et rapprochement bancaire**, **annulation et extourne d'écritures**, états financiers,
  droits du comptable.
- **Intermédiaire** : clôture mensuelle, immobilisations, multi-devises, relevés bancaires, comptabilité
  analytique et rentabilité (par équipement, zone ou commercial).
- **Avancé** : clôture annuelle, consolidation multi-sociétés, tableaux de bord du DAF (lien avec le palier
  Données et KPI).
- **Labs** : `compta-deb-1` Tenir la comptabilité d'un mois : factures, paiements, rapprochement.
- **Découpage** (18 chapitres) : Stagiaire 1 (10 retrouver une pièce), Junior 8 (01 à 06, 11 relances, 12 notes de frais),
  Confirmé 7 (07 à 09, 13 immobilisations, 14 budgets, 15 devises, 16 TVA), Expert 1 (17 intersociétés),
  Responsable SI 1 (18 trésorerie). Le chapitre 16 est à valider par un expert-comptable.
- **Lab ajouté** : `compta-int-1` Clôturer l'exercice d'une société de services (Conf).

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

## 15. Données et tableaux de bord
Module `donnees`. Début du parcours qui mène au responsable SI. Deux règles : on corrige dans Odoo, jamais en SQL ; un
chiffre sans définition, source, période et responsable n'est pas un indicateur.
- **Stagiaire** : lire un tableau de bord et remonter à la source, signaler une donnée fausse avec sa preuve.
- **Junior** : filtres, groupements et favoris partagés ; tableau croisé, graphique et export ; feuille de calcul reliée
  (Enterprise) ; nettoyage (Enterprise) et fusion.
- **Développeur** : export par l'API et préparation d'un fichier en Python, rapport d'analyse sur une vue SQL.
- **Confirmé** : mesure de la qualité, correction à la source, archivage ou suppression, tableau de bord d'un métier.
- **Expert** : liaison avec Power BI, Metabase ou Excel, entrepôt de données, rapports envoyés automatiquement.
- **DevOps** : copie en lecture, accès aux données, anonymisation.
- **Labs** : `donnees-deb-1` Deux marges pour les mêmes ventes (Stg) · `donnees-deb-2` Les cinq questions du directeur (Jr) ·
  `donnees-deb-3` Un fichier clients et articles à remettre en état (Jr) · `donnees-int-1` Deux ans de ventes à préparer
  pour l'analyse (Dev, espace de code) · `donnees-int-2` Quarante boutiques, un seul fichier clients fiable (Conf) ·
  `donnees-ava-1` Trois sociétés, une photo par mois (Exp, espace de code).
- **Suite, pour le RSI** : `kpi`, `analyse` et `pilotage`, décrits dans `docs/programme/pilotage-rsi.md`.

## 16. Abonnements (Enterprise)
Module `abonnements`, prérequis : Ventes.
- **Stagiaire** : lire un abonnement et répondre à « Quand suis-je facturé ? ».
- **Junior** : plans, produits et périodicité ; paiement automatique et échecs ; changement de formule au prorata ;
  renouveler, suspendre, résilier.
- **Confirmé** : revenu récurrent, attrition, contrats mal facturés, droits.
- **Développeur** : prélèvement récurrent par mobile money.
- **Expert** : reprendre un portefeuille existant.
- **Lab** : `abonnements-deb-1` Six dossiers d'un fournisseur d'accès internet (Jr).

## 17. Assurance : contrats et sinistres (filière)
Module `assurance`, prérequis : Abonnements et Comptabilité. Filière facultative, absente du radar de compétences.
Odoo n'a pas d'application d'assurance : les cours et les labs utilisent une application sur mesure fictive (produits,
garanties, polices, sinistres), construite par `content/aventure/profils/assurance/base.py`. Un lab la demande avec
`profil: assurance`.
- **Stagiaire** : vocabulaire, « suis-je couvert ? », déclaration d'un sinistre.
- **Junior** : produits et garanties, souscription et avenant, avis d'échéance, encaissement et reçu, reconduction.
- **Confirmé** : calcul des droits, décès d'un assuré, vie d'un sinistre, prorata et avoir, impayés, assurance vie,
  courtiers, primes acquises.
- **Développeur** : modules contrats et sinistres, moteur de calcul testé.
- **Expert** : primes, reçus et piste d'audit, portail de l'assuré.
- **RSI** : conformité et paramètres datés, sinistralité et indicateurs.
- **Labs** : `assurance-deb-1` (Stg) · `assurance-deb-2` (Jr) · `assurance-int-1`, `-int-2`, `-int-3` (Conf) ·
  `assurance-int-4` (Dev, espace de code) · `assurance-ava-1` (Exp, espace de code).

**À faire valider avant d'enseigner ces règles comme sûres.** Les articles du code CIMA viennent d'une transcription
non officielle de 2019 et de règlements scannés.
- **Juriste** : article 74 (délais de versement, modifié en 2022 puis en 2025 ; texte de 2025 non trouvé), article 13
  (paiement de la prime ; il ne mentionne pas de suspension), articles 21 et 14 (préavis, avis d'échéance), article 231
  (offre d'indemnité), bénéficiaire mineur ou décédé, données de santé, contenu obligatoire d'un reçu de prime.
- **Expert-comptable et actuaire** : provision des primes non acquises (article 334-10), comptes de capital et
  d'indemnité, taxe sur les primes, TVA d'un garage payé directement, comptes du mobile money.

## 18. Logistique et distribution (filière)
Module `logistique`, prérequis : Inventaire. Filière facultative, absente du radar de compétences.
- **Stagiaire** : une matinée au quai.
- **Junior** : code-barres (Enterprise), colis et étiquettes, transporteurs et frais de port, flotte.
- **Confirmé** : lots et vagues de préparation, cross-docking, tournées, rappel de lot chez un distributeur, écarts entre
  stock théorique et stock réel.
- **Développeur** : frais de port et tournées sur mesure. **Expert** : gros volumes de mouvements. **RSI** : indicateurs.
- **Labs** : `logistique-deb-1` (Stg) · `logistique-deb-2` (Jr) · `logistique-int-1`, `-int-2` (Conf).
- **Odoo 19** : aucune route de cross-docking n'est livrée. Il faut deux règles (tirer d'Entrée vers Clients, acheter
  vers Entrée) et au moins deux étapes à la réception et à la livraison.

**À faire valider** : obligations et messages d'un rappel de lot (juriste), charge utile et règles des poids lourds
(transporteur ou autorité), répartition des charges logistiques (contrôleur de gestion).

## 19. Transport maritime et transit (filière)
Module `transit`, prérequis : Inventaire et Comptabilité. Filière facultative, absente du radar de compétences.
Odoo n'a pas d'application de transit : certains labs utilisent une application sur mesure fictive (dossiers, conteneurs,
documents, frais), construite par `content/aventure/profils/transit/base.py` et demandée avec `profil: transit`.
- **Stagiaire** : acteurs et documents d'une importation, connaissement et colisage, « où est mon conteneur ? ».
- **Junior** : incoterms, conteneurs et EVP, commande à l'import, coûts d'approche, dossier suivi par étapes.
- **Confirmé** : répartition et correction des coûts, liquidation douanière, débours et honoraires, écarts de change,
  avarie et manquant.
- **Développeur** : dossier de transit, surestaries et détention, fiche de coût PDF. **Expert** : suivi par API.
  **RSI** : indicateurs.
- **Labs** : `transit-deb-1` (Stg) · `transit-deb-2` (Jr) · `transit-int-1`, `-int-2` (Conf) · `transit-int-3` (Dev,
  espace de code).

**À faire valider avant d'enseigner ces règles comme sûres.** Les taux et les grilles de frais sont fictifs.
- **Commissionnaire en douane** : ordre des formalités et rôle de la FDI, du BSC, du RFCV et du BAE, liquidation et base
  de la TVA (source non ivoirienne), pièces du dossier, conditions des compagnies maritimes.
- **Juriste** : connaissement et réserves, transfert du risque, délais de réclamation, refacturation des dépassements.
- **Expert-comptable** : frais à inclure dans le coût, débours (compte 473100), TVA d'importation (compte 445200, double
  comptage possible avec la taxe « 18% EX »), acomptes et écarts de change, manquants et indemnités.

---

## Applications hors programme

Odoo 19 propose d'autres applications que ces 25 modules (collaboration, commerce de détail, services, marketing,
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
