# Espace de code des labs — fonctionnement, sécurité, limites

Certains labs (Python, contrôleurs HTTP, OWL, modules sur mesure) demandent d'écrire de vrais fichiers de module.
L'apprenant les écrit dans un onglet « Code » de la page du lab, clique sur **Appliquer**, puis vérifie le résultat
dans l'onglet « Odoo ». Ce document décrit la mécanique, les règles de sécurité qui s'y appliquent et ce qui n'est
**pas** couvert. Statuts : **prouvé** (exécuté sur un vrai Odoo 19), **testé** (tests automatiques), **estimé**.

## 1. Vue d'ensemble

```
Navigateur ── onglet Code (CodeMirror) ──► API /labs/sessions/{id}/workspace ──► Docker
                                                                                  │
   lab.yaml  « workspace: modules, starter, ouvrir »                              ▼
   starter/  fichiers de départ copiés au démarrage          conteneur du lab : /mnt/extra-addons (volume du lab)
                                                              Odoo --workers=0, même sécurité que les autres labs
```

- **Au démarrage du lab** : les fichiers de `starter/` sont déposés dans `/mnt/extra-addons` (archive tar,
  propriétaire `odoo` uid 100 / gid 101, **date de modification réelle**) avant le démarrage d'Odoo.
- **Édition** : la liste, la lecture, l'écriture et la suppression de fichiers passent par l'API (jamais d'accès direct
  au conteneur depuis le navigateur). L'éditeur enregistre tout seul 1,5 s après la dernière frappe, et à chaque
  changement de fichier ou clic sur « Appliquer ».
- **Appliquer** : un **second processus Odoo** est lancé dans le même conteneur (`odoo -i` pour un module absent,
  `-u` pour un module installé, `--stop-after-init --no-http`, ≈ 5 s) pendant que le serveur tourne. S'il réussit, le
  serveur redémarre pour charger le nouveau code (≈ 3 s) et la page recharge le cadre Odoo. S'il échoue (syntaxe,
  XML invalide, dépendance manquante), **le serveur n'est pas touché** : l'apprenant reçoit les erreurs et continue à
  utiliser l'Odoo précédent.
- **Correction** : le correcteur (hors du lab) lit les fichiers de l'apprenant (`ctx.files`), appelle Odoo par JSON-2
  avec des clés d'API, et envoie de vraies requêtes HTTP au serveur (`ctx.http`) pour les contrôleurs.

## 2. Ce qui est vérifié, et comment

| Point | Preuve |
| --- | --- |
| Fichiers de départ présents dans le conteneur, module non installé au départ | prouvé (`scripts/prove_lab.py`, 4 labs) |
| Code cassé refusé, erreurs lisibles, **serveur intact** | prouvé (4 labs : erreur de syntaxe Python ou XML invalide) |
| Bon code installé, Odoo redémarre, correcteur passe | prouvé (4 labs : `python-deb-1`, `modules-sur-mesure-int-1`, `controleurs-deb-1`, `owl-deb-1`) |
| Fichiers conservés après mise en veille puis reprise du lab | prouvé (`python-deb-1`) |
| Ordre des commandes d'« Appliquer » (nettoyage, installation, redémarrage seulement si succès, verrou toujours libéré) | testé (`tests/test_workspace.py`, faux Docker) |
| Droits : seul le propriétaire de la session accède aux fichiers (404 sinon), CSRF sur les écritures | testé |
| Déblocage des labs par les cours | testé (`tests/test_labs.py`, `tests/test_academie.py`) |

**Piège rencontré (documenté pour ne pas y revenir)** : Python ne recompile pas un fichier si sa date et sa taille
sont inchangées. Un fichier écrit avec une date ancienne et de même taille faisait redémarrer Odoo avec l'**ancien**
code. Corrigé de deux façons : les fichiers sont écrits avec leur date réelle, et les dossiers `__pycache__` sont
supprimés avant chaque installation.

## 3. Règles de sécurité de l'espace de code

Elles complètent la section H de `docs/securite/regles-securite.md` (règles L7 à L10).

1. **Périmètre fermé** : seuls les chemins sous `/mnt/extra-addons/<module du lab>/` sont acceptés. Chaque segment est
   limité à des lettres minuscules, chiffres, `_`, `-`, `.` (pas de `..`, pas de fichier caché) ; extensions permises :
   `.py .xml .csv .js .scss .css .json .po .md .txt` ; 6 niveaux de dossiers au plus, 160 caractères de chemin.
2. **Limites de taille** : 128 Kio par fichier, 80 fichiers, 1 Mio au total. Au-delà : refus clair (422).
3. **Pas d'interprétation par un shell** : les commandes du moteur reçoivent les chemins comme arguments séparés ; les
   noms de modules sont validés par expression régulière avant d'entrer dans la seule commande passée à `sh -c`.
4. **Le code de l'apprenant ne s'exécute que dans son lab** : même conteneur (capacités retirées, `no-new-privileges`,
   512 processus, 1200 Mo, 1 CPU, réseau interne sans Internet). Le second processus d'« Appliquer » partage ces
   limites. Il est borné à 150 s (`timeout -k 5`), une seule application à la fois par lab (verrou dans le conteneur,
   409 sinon), 30 applications par 10 minutes et par utilisateur (429 au-delà), 120 écritures par minute.
5. **Aucun contenu dans les journaux** : l'événement d'audit `lab_apply` ne garde que l'identifiant du lab et
   « ok » ou « échec ». Le contenu des fichiers et la sortie d'Odoo ne sont jamais écrits dans l'audit.
6. **Sortie d'Odoo filtrée** : seuls les avertissements, erreurs et traces sont renvoyés (300 caractères par ligne,
   60 lignes), et dans une trace seules les étapes du **code de l'apprenant** sont gardées (celles d'Odoo noient
   l'erreur et révèlent le chemin de l'installation).
7. **Navigateur** : l'éditeur (CodeMirror 6, versions exactes dans `package.json`) est chargé à la demande et respecte
   la CSP stricte : ses feuilles de style portent le nonce de la requête (balise `csp-nonce` du layout), aucun
   `unsafe-inline`.
8. **Fin de vie** : à la suppression du lab, le conteneur est retiré **avec son volume** (`v=True`) ; rien ne reste.

## 4. Ce que cet espace ne couvre pas (limites connues)

| Limite | Conséquence | Piste |
| --- | --- | --- |
| **Pas de quota de disque** sur le volume du module | Un module malveillant ou boguant peut écrire beaucoup dans le volume du lab (borné dans le temps : 3 h maximum, suppression avec le volume) | En production : système de fichiers XFS avec quotas de projet (`--storage-opt size`) sur le disque des labs |
| Odoo 19 uniquement | Aucun lab de code sur 17 et 18 | Adapter les squelettes et les correcteurs |
| **OWL : pas de rendu réel** vérifié par le correcteur (niveau A) | Le correcteur lit la structure (état, gabarit, enregistrement, assets), pas l'affichage. L'apprenant voit le résultat dans l'onglet Odoo | Navigateur sans interface dans un conteneur à part (hors périmètre) |
| Une application à la fois par lab | Un second clic pendant l'application reçoit « déjà en cours » | — |
| « Appliquer » coupe l'Odoo du lab ≈ 3 s | Le cadre Odoo est masqué avec un message pendant ce temps | — |
| **Bouton « Lancer les tests du module » non réalisé** | Les labs se corrigent par le bouton « Vérifier mon travail » seulement | À planifier si les apprenants en ont besoin |
| Sauvegarde sur le serveur seulement | Un lab supprimé (30 min sans activité, 3 h maximum) emporte les fichiers : l'apprenant relance un lab neuf | Export des fichiers (non demandé) |

## 5. Ajouter un lab avec espace de code

1. `lab.yaml` : ajouter `workspace: {modules: [mon_module], starter: starter, ouvrir: mon_module/chemin/fichier.py}`.
2. `starter/mon_module/…` : un module **valide et installable** (manifeste, `__init__.py`, fichiers listés dans
   `data` présents) mais incomplet. Les fichiers de départ sont limités par les mêmes règles que ceux de l'apprenant.
3. `check.py` : utiliser `ctx.odoo` (état d'Odoo), `ctx.as_user("login")` (droits réels d'un utilisateur déclaré dans
   `api_key_users`), `ctx.files` (`paths()`, `read()`), `ctx.http` (requêtes vers le serveur du lab). Un code
   `garde-…` doit réussir avant et après.
4. `solve.py` : `FILES = {chemin: contenu}` (la bonne solution) ; `BROKEN = {chemin: contenu}` facultatif pour choisir
   le fichier que la preuve casse (par défaut : une erreur de syntaxe dans le premier `.py` hors manifeste).
5. `uv run python scripts/prove_lab.py <lab>` doit afficher **PREUVE FAITE** (code cassé refusé, bon code accepté,
   mise en veille puis reprise).
