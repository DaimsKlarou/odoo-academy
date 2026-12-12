# Labs des parcours techniques (phase 1)

Les parcours Fondations, Développement, DevOps et sécurité, et Projet SI ont maintenant leurs premiers labs.
Même moteur et mêmes règles que les modules fonctionnels (voir `modules-fonctionnels.md`) : un ticket client,
une instance Odoo isolée par apprenant, un correcteur qui lit le résultat sur l'instance.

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

## Ce que la phase 1 ne couvre pas encore

| Parcours | Manque | Besoin d'infrastructure |
| --- | --- | --- |
| Python, PostgreSQL | Aucun lab | Exercices dans le navigateur, ou console SQL en lecture seule |
| Contrôleurs HTTP, OWL | Aucun lab | Espace de code (éditeur, fichiers, bouton de mise à jour du module, correcteur étendu) |
| Modules sur mesure (vrais fichiers de module) | Le lab actuel passe par l'interface technique | Espace de code |
| DevOps | Aucun lab | Bac à sable d'exploitation (terminal web, vérification de fichiers) ; règle L6 : pas de DevOps imbriqué sur les nœuds de la plateforme |
| Versions 17 et 18 | Labs en 19 seulement | Adapter seeds et correcteurs |
