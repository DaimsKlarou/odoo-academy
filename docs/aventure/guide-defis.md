# Guide de création d'un défi d'aventure (lab sur mesure)

Un défi est une vraie instance Odoo dans laquelle l'aventurier explore, trouve les problèmes, les corrige,
puis valide. Modèle de référence COMPLET et prouvé : `content/aventure/defis/v01-m01/` (lis ses 4 fichiers) et
le profil `content/aventure/profils/gestion/`. Moteur : `apps/api/app/labs/` et `apps/api/app/aventure.py`.

## Fichiers d'un défi : `content/aventure/defis/vNN-mMM/`
- `defi.yaml` : id (= nom du dossier), ville, titre, niveau, `profil`, versions `[19]`, points, temps_reference_minutes,
  detail (1 à 4), problemes (= nombre de vérifications `pb-`), ticket (client, commune, interlocuteur, priorite, message),
  indices (3), explication.
- `seed.py` : `def seed(odoo)` injecte le scénario par API (client JSON-2 : `odoo.call(modèle, méthode, ids=[...], **kwargs)`,
  `odoo.search_read(modèle, domaine, champs, **kw)`). Seules les méthodes publiques sont appelables (pas de `_privée`) ;
  pour les assistants : `create` du wizard avec `context={"active_model":..., "active_ids":[...]}` puis la méthode.
- `check.py` : `CHECKS = [(code, libellé, fonction)]`, fonction(ctx) -> (bool, détail) ; `ctx.odoo` = client administrateur.
  Codes `pb-xxx` = un problème à corriger (leur nombre = `problemes`). Codes `garde-xxx` = protections contre les
  corrections destructrices (suppression de données, annulation abusive, droits élargis) : elles doivent réussir AVANT et APRÈS.
  Les vérifications doivent accepter TOUTES les corrections légitimes (par l'interface ou autrement), pas une seule façon.
- `solve.py` : `def solve(odoo)` applique la bonne correction (preuve automatique).
- Un profil partagé `content/aventure/profils/<nom>/{profil.yaml, base.py}` : modules à installer + données saines communes
  (script `odoo shell`, Odoo 19, voir `gestion`). Réutilise un profil existant quand c'est possible ; crée-en un nouveau
  seulement si les modules diffèrent. Le seed du défi ne crée que le scénario et ses anomalies.

## Progression de la difficulté (champ `detail`, nombre de problèmes)
- detail 1 (villes 1-2) : 2 problèmes. Le message du client cite les modules et ce qui ne va pas ; les libellés des
  vérifications sont visibles. Indices payants précis.
- detail 2 (villes 3-4) : 2-3 problèmes. Symptôme décrit sans la cause ; modules évoqués vaguement.
- detail 3 (villes 5-7) : 3 problèmes. Message de client vague (aucun module cité, ressenti utilisateur) ; seul « Problème n »
  s'affiche à la vérification. Indices plus évasifs.
- detail 4 (villes 8-10) : 4 à 6 problèmes (ville 10 : 6 ou plus, plusieurs modules). Dossier client complet et touffu : contexte
  de l'entreprise, plusieurs doléances mélangées dont certaines ne sont pas des problèmes (fausses pistes). Aucun indice sur
  les modules concernés. Ville 10 = problématique client complète à résoudre de bout en bout.
Points : 100 + 10 × (ville − 1). `temps_reference_minutes` : 25 (ville 1) à 60+ (ville 10), réaliste pour un bon consultant.

## Règles
- Odoo 19 uniquement. Entreprises, personnes et montants FICTIFS (Abidjan : Plateau, Cocody, Treichville, Yopougon, Marcory, Vridi ;
  FCFA/XOF, TVA 18 %). N'utilise JAMAIS de donnée réelle des projets de l'utilisateur (`~/Documents/work/odoo19/custom_19/`,
  `~/Documents/ODOO 19/`) : inspire-toi seulement des TYPES d'incidents, anonymisés ; pas de nom de client, boutique, personne,
  matricule, montant ou e-mail réels. Pas de secret.
- Les anomalies doivent être réalistes et découvrables dans l'interface Odoo (menus, paramètres, enregistrements), corrigeables
  sans code. Chaque problème a une cause racine claire. Évite les anomalies introuvables (état interne caché).
- Les corrections « destructrices » (supprimer les données pour repartir à zéro) doivent être pénalisées par une `garde-`.
- Les textes du ticket sont en français, comme un vrai message de client. L'explication détaille causes et corrections.
- Après `seed`, la base doit contenir l'état de départ ; le correcteur est exécuté par l'API hors du lab.

## Preuve obligatoire
`cd ~/Documents/work/odoo-academy/apps/api && uv run python scripts/prove_defi.py vNN-mMM` (lance un lab Docker réel,
vérifie AVANT échec des `pb-`, protections OK, applique solve.py, vérifie APRÈS tout OK). Un défi n'est publié que si la preuve
affiche « PREUVE FAITE ». La première construction d'un nouveau profil prend plusieurs minutes. Lance UNE preuve à la fois ;
en cas d'erreur Docker (mémoire, conteneur existant), attends 30 s et relance. Si un module de profil échoue à s'installer,
essaie un jeu de modules plus petit. Valide aussi que le chargement du catalogue reste correct :
`uv run python -c "from pathlib import Path; from app.labs.catalog import load_adventure_labs; print(sorted(load_adventure_labs(Path('../../content'))))"`.
