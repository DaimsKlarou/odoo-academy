# Guide de rédaction des cours

Objectif : à la fin d'un module, l'apprenant sait **configurer le module de bout en bout sans aide**, **expliquer
au client sans détour** le mécanisme et le processus, appliquer les **bonnes pratiques** et éviter les **erreurs
classiques**. Un cours qui se contente de lister des boutons a échoué.

## 1. Format d'un fichier

Un fichier par leçon : `content/cours/<module>/NN-<slug>.yaml` (`NN` sur deux chiffres, à partir de `01` ; les
modules approfondis — Ventes, Achats, Inventaire, Comptabilité, Point de vente — en comptent au moins 8).

```yaml
id: inventaire-04            # <module>-NN, unique, stable (ne jamais renuméroter une leçon publiée)
module: inventaire           # clé du dossier (compta pour la comptabilité)
niveau: debutant             # debutant | intermediaire | avance
cible: Jr                    # Stg | Jr | Dev | Conf | Exp | DevOps | RSI (règle 6 de modules-fonctionnels.md)
ordre: 4                     # ordre parmi les chapitres de la même cible
titre: Réapprovisionnement : règles min/max et délais
duree_minutes: 25
xp: 40
lab: inventaire-deb-1        # un lab du même module, si possible de la même cible
contenu: |
  ## Titre de diapositive
  ...
questions:
  - id: q1
    enonce: ...
    choix: [A, B, C, D]      # 4 choix, la bonne réponse n'est jamais toujours à la même place
    reponse: 2               # index 0-based
    explication: ...
```

Le contenu est du Markdown restreint, rendu en **diapositives** : chaque `## Titre` ouvre une diapositive.
Seuls ces éléments existent : paragraphes, listes `- `, étapes numérotées `1. `, `**gras**`, `*italique*`,
`` `code` ``. Pas de tableaux, pas de HTML, pas d'images, pas de titres `###`.

### Diapositives à rôle (reconnues par le préfixe du titre)

| Préfixe du titre `##` | Rendu | Usage |
|---|---|---|
| `À retenir` | encart récapitulatif | dernière diapositive de chaque leçon : 4 à 6 points |
| `Bonne pratique : …` | encart vert | une règle d'or, avec sa raison |
| `Erreur à éviter : …` (ou `Pièges …`) | encart rouge | l'erreur, sa conséquence visible, le correctif |
| `Au client : …` (ou `Comment l'expliquer au client`) | encart bleu | la phrase prête à dire au client, sans jargon |
| tout autre titre | diapositive normale | concept, configuration, processus |

Les listes numérotées `1. 2. 3.` sont rendues comme un **parcours d'étapes** : à utiliser pour toute
configuration pas à pas (menu → réglage → résultat attendu). Une liste à puces sert aux énumérations.

Dans `test-niveau.yaml`, `cible:` en tête vaut pour toute la banque ; une question peut porter la sienne. Il faut au
moins 15 questions à la portée d'un grade pour que le test lui soit proposé. Ne citez jamais un autre chapitre par son
numéro : l'apprenant voit une numérotation qui dépend de son grade. Citez son titre.

## 2. Structure obligatoire d'une leçon (1 200 à 1 800 mots)

1. **Le besoin métier** (2-3 paragraphes) : quel problème de l'entreprise ce chapitre résout, avec un
   scénario concret (entreprise fictive d'Abidjan, montants en FCFA, unités m², cartons, sacs, palettes).
2. **Le mécanisme** : comment Odoo modélise la chose (objets, statuts, écritures/mouvements générés). Nommer
   les modèles techniques entre backticks seulement quand ça aide un consultant (`stock.rule`).
3. **Configuration pas à pas** : étapes numérotées avec le **chemin de menu exact d'Odoo 19**, les cases à
   cocher, l'**ordre** à respecter et les **prérequis** (« activer X avant Y »).
4. **Le processus au quotidien** : qui fait quoi, statuts, documents produits, impacts sur les autres modules
   (stock, comptabilité, achats/ventes).
5. **Les cas particuliers** : retours, annulations, avoirs, quantités partielles, devises, litiges, corrections.
6. **Bonne pratique** (≥ 1 diapositive) et **Erreur à éviter** (≥ 1 diapositive, avec le symptôme que
   l'utilisateur verra).
7. **Au client** (1 diapositive) : comment expliquer le mécanisme en 3 à 5 phrases simples, sans jargon.
8. **À retenir**.

Chaque leçon doit comporter **8 à 12 diapositives** et au moins **une situation chiffrée** (ex. « stock 120 m²,
minimum 100, maximum 400, délai 7 jours → Odoo propose de commander 280 m² »).

## 3. Questions (QCM)

- **5 à 6 questions par leçon**, au moins 3 en **mise en situation** (« Un client … Que faites-vous ? »).
- Les mauvaises réponses sont des erreurs réelles de débutants, pas des absurdités.
- L'`explication` dit **pourquoi** et renvoie au mécanisme ; elle fait 1-2 phrases.
- Ne pas poser de question dont la réponse est dans l'énoncé ; varier la position de la bonne réponse.

## 4. Exactitude (Odoo 19)

- Vérifier chaque libellé de menu, champ et comportement dans le **code source Odoo 19** (modules `stock`,
  `purchase`, `sale`, `account`, `l10n_syscohada`… dans `~/Documents/work/odoo19/addons_community/addons`),
  les fichiers de vues `views/*.xml`, les traductions `i18n/fr.po` pour le **libellé français exact**.
- Les fonctions **Enterprise** (comptabilité avancée, rapprochement bancaire, états financiers dynamiques,
  immobilisations) sont signalées comme telles ; leur source est dans
  `~/Documents/work/odoo19/addons_enterprise`.
- Quand Odoo 17/18 diffère (ex. « Article stockable » → « Suivre l'inventaire »), le dire en une phrase.
- Ne jamais affirmer un comportement non vérifié. Si un point est incertain, le retirer.

## 5. Contraintes de contenu

- **Aucune donnée réelle d'un client** : jamais de nom de société, de personne, de produit ou de prix réel.
  Entreprises fictives d'Abidjan (ex. Céramiques du Plateau, Matériaux du Banco), devise **FCFA**,
  TVA **18 %**, plan comptable **SYSCOHADA** (classes 1 à 9).
- Le français est soigné, les phrases courtes, le ton d'un formateur qui parle à un futur consultant.
- Pas de promesse de fonctionnalité qu'Odoo n'a pas ; pas de contournement dangereux (accès base de données,
  suppression d'écritures) présenté comme une bonne pratique.
- Chaque leçon garde `lab: <module>-deb-1`. Ne pas créer ni modifier de lab, de test Python ni de code applicatif.

## 6. Vérifications avant livraison

```bash
cd apps/api && uv run python - <<'PY'
from pathlib import Path
from app.academie import load_courses
c = load_courses(Path("../../content"))
for m in ("inventaire", "achats", "ventes", "compta", "pos"):
    ls = c.module_lessons(m)
    print(m, len(ls), [len(l.contenu.split()) for l in ls])
PY
```

Le chargement ne doit lever aucune erreur ; chaque leçon doit dépasser 1 200 mots et chaque module approfondi
compter au moins 8 leçons. Rechercher aussi les noms interdits (`grep -ril` sur les noms de clients réels du projet).
