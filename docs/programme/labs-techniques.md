# Labs des parcours techniques (phases 1 et 2)

Les parcours Fondations, Développement, DevOps et sécurité, et Projet SI ont leurs labs.
Même moteur et mêmes règles que les modules fonctionnels (voir `modules-fonctionnels.md`) : un ticket client,
une instance Odoo isolée par apprenant, un correcteur qui lit le résultat sur l'instance.

## Règle de déblocage (tous les labs de cours)

**Un lab se mérite.** Il apparaît dans « Mes labs » seulement quand l'apprenant a **terminé toutes les leçons du
module** (leçons et exercices) **ou réussi le test de niveau** du module, pour sa version d'Odoo. Un lien direct vers un
lab verrouillé affiche « Ce lab est verrouillé » et renvoie aux cours ; l'API refuse (403) la liste, le détail, le
préchargement et le démarrage. Un module sans leçon reste verrouillé. Les défis d'aventure gardent leur propre
déblocage. Règle de sécurité L10 (`docs/securite/regles-securite.md`).

## Ce que couvre la phase 1

Chaque lab est **réalisable dans l'interface d'Odoo**, sans éditeur de code ni terminal : c'est ce que permet
le moteur actuel. Version Odoo : **19 uniquement** (un apprenant sur 17 ou 18 voit « Labs en préparation pour
Odoo 17/18 » dans ces sections).

| Lab | Parcours | Ce que l'apprenant fait | Ce que le correcteur lit |
| --- | --- | --- | --- |
| `securite-deb-1` | DevOps et sécurité | Archiver un ancien compte, isoler un vendeur, retirer un droit d'administration, passer les inscriptions sur invitation | Droits réels de chaque utilisateur (appels faits **avec leur compte**), historique conservé |
| `debogage-deb-1` | Développement | Lire le traceback dans le journal, corriger une automatisation et une action serveur qui plantent | Confirmer un devis et lancer l'action sur un devis vide, plus protections |
| `orm-deb-1` | Fondations | Action serveur Python (archivage, étiquetage en masse) et champ calculé `x_nb_commandes` | Résultats en base, champ à jour après une nouvelle confirmation |
| `api-rest-deb-1` | Fondations | Importer 40 commandes depuis un JSON par l'API JSON-2, sans doublon, rejouable | Une seule commande et un seul client par référence / e-mail, montants = prix Odoo |
| `modules-sur-mesure-deb-1` | Développement | Modèle, champs, vues, menu et droits d'un suivi sur mesure, sans fichier de module | Fonctionnalité testée **avec un technicien**, pas avec l'administrateur |
| `architecture-deb-1` | Fondations | Réactiver et espacer des actions planifiées, corriger et figer `web.base.url` | Actions planifiées et paramètres système |
| `gestion-projet-deb-1` | Projet SI | Qualifier 8 besoins en fit-gap, prioriser les gaps, planifier la recette avant la mise en production | Étiquettes attendues, échéance ≥ 2 semaines avant la fin du projet |

## Conventions de correction

- `CHECKS = [(code, libellé, fonction)]` ; une fonction renvoie `(réussi, détail)`.
- Un code qui commence par **`garde-`** est une protection : elle doit réussir **avant et après**. Les autres
  doivent échouer avant et réussir après.
- Les messages d'échec disent **combien** de choses sont fausses, jamais lesquelles, quand la difficulté est
  justement de les trouver (fit-gap, priorités).
- Toute méthode légitime est acceptée : le correcteur lit l'état final, pas la procédure.

## Preuve avant publication

Chaque lab a un `solve.py` (la bonne correction, jamais montrée à l'apprenant). Le script
`apps/api/scripts/prove_lab.py <lab>` démarre un vrai lab, vérifie que les contrôles échouent avant,
applique `solve.py`, vérifie qu'ils réussissent après, puis arrête le lab. Un lab n'est publié que s'il
affiche « PREUVE FAITE ». À lancer **un lab à la fois** (mémoire de la VM Docker).

## Phase 2 : labs avec espace de code

Ces labs s'ouvrent sur deux onglets : **Code** (éditeur, arborescence du module, bouton « Appliquer ») et **Odoo**.
L'apprenant complète un module au squelette fourni, clique sur « Appliquer » (installation ou mise à jour du module,
redémarrage d'Odoo), vérifie dans l'onglet Odoo, puis clique sur « Vérifier mon travail ». Fonctionnement, sécurité
et limites : `docs/infra/espace-de-code.md`. Version Odoo : **19 uniquement**.

| Lab | Parcours | Ce que l'apprenant écrit | Ce que le correcteur lit (preuve sur Odoo 19 faite) |
| --- | --- | --- | --- |
| `python-deb-1` | Développement | Un module de tarif de livraison : regroupement des poids par commune, tarif par tranche, refus des poids invalides (`UserError`), option express par héritage et `super()` | Appels JSON-2 sur le modèle, message d'erreur, lecture du code (`super()` dans `express.py`) |
| `modules-sur-mesure-int-1` | Développement | Un journal des visites clients : modèle et champs, droits sans suppression, règle « chaque commercial voit ses visites », onglet hérité sur la fiche contact | Visites créées et lues **avec les droits de deux commerciaux**, suppression refusée, vue réelle de la fiche contact |
| `controleurs-deb-1` | Développement | Une route webhook `POST /webhook/paiement` : signature HMAC-SHA256, 401 / 400 / 200, sans doublon | Vrais appels HTTP (bonne signature, fausse, corps modifié, corps invalide, doublon) et lecture de `hmac.compare_digest` |
| `owl-deb-1` | Développement | Un compteur de colis en OWL : état réactif, gabarit, enregistrement comme action cliente, assets du manifeste | **Structure** du composant (état, gabarit, enregistrement, assets) ; pas de rendu dans un navigateur |

Les leçons des modules Python, Contrôleurs et OWL pointent vers leur lab ; `modules-sur-mesure-int-1`
apparaît avec `modules-sur-mesure-deb-1` quand le module est terminé.

## Ce que les phases 1 et 2 ne couvrent pas encore

| Parcours | Manque | Besoin d'infrastructure |
| --- | --- | --- |
| PostgreSQL | Aucun lab (non autorisé à ce jour) | Console SQL en lecture seule, ou exercices dans le navigateur |
| DevOps | Aucun lab (non autorisé à ce jour) | Bac à sable d'exploitation (terminal web, vérification de fichiers) ; règle L6 : pas de DevOps imbriqué sur les nœuds de la plateforme |
| OWL | Le correcteur ne vérifie pas le rendu | Navigateur sans interface dans un conteneur à part |
| Tous les labs de code | Pas de bouton « Lancer les tests du module » ; pas de quota de disque sur le volume du module | Voir `docs/infra/espace-de-code.md`, section 4 |
| Versions 17 et 18 | Labs en 19 seulement | Adapter seeds, squelettes et correcteurs |
