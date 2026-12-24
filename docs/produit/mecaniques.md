# Mécaniques de la plateforme

Ce document décrit comment l'apprenant progresse, gagne de l'expérience et prouve son niveau.
Les mécaniques s'inspirent d'une analyse de la plateforme NetCraft (formation réseau gamifiée), transposées
au métier Odoo. Aucun texte, visuel ni élément de marque de NetCraft n'est repris : seulement des principes
pédagogiques et de jeu.

Voir aussi : [notifications-progression.md](notifications-progression.md) (objectif quotidien, maîtrise, rappels).

---

## 1. Vue d'ensemble : une carrière, pas un catalogue

L'apprenant ne choisit pas des cours dans une liste : il **fait carrière** dans un cabinet de conseil Odoo
fictif basé à Abidjan. Il commence stagiaire et finit responsable SI. Chaque promotion se gagne en apprenant
(Académie), en travaillant (tickets clients) et en passant un entretien.

```
Académie (cours + exercices)  ──►  Tickets clients (labs réels)  ──►  XP
            ▲                                                          │
            │                                                          ▼
   nouvelles leçons  ◄──  Grade supérieur  ◄──  Entretien d'embauche  ◄┘
```

## 2. Les 7 grades

| # | Grade | Condition d'accès à l'entretien | Ce que le grade atteste |
|---|---|---|---|
| 1 | Stagiaire Odoo | Tronc commun validé (palier 0 + F1 + F2 bases) | Navigation, droits, architecture générale, Python de base |
| 2 | Consultant fonctionnel junior | 1 500 XP + tickets du grade 1 | Modules principaux configurés de bout en bout |
| 3 | Développeur Odoo junior | 4 000 XP + modules ORM, vues, sécurité, contrôleurs | Module sur mesure propre, testé, sécurisé |
| 4 | Consultant-développeur confirmé | 7 500 XP + OWL, API, débogage | Tickets complexes mêlant configuration et code |
| 5 | Expert technique | 11 000 XP + F4 ORM avancé, F5 PostgreSQL, intégrations | Performances, architecture, intégrations critiques |
| 6 | Ingénieur DevOps Odoo | 15 000 XP + palier 6 | Hébergement, CI/CD, supervision, sécurité |
| 7 | Responsable SI / architecte Odoo | 30 000 XP + palier 7 + projet final | Pilotage complet d'un projet client |

Les seuils d'XP sont des valeurs de départ, à ajuster après la première promotion d'apprenants.

### Entretien d'embauche (une fois par grade)
- **4 épreuves** : questions techniques, exercice pratique chronométré dans un lab, mise en situation client
  (ticket inédit), échange oral simulé avec un recruteur (questions ouvertes, notées sur grille par un mentor
  ou avec l'aide de l'IA).
- **Réussite** : 70 % au total **et** au moins 50 % à chaque épreuve.
- **Échec** : rapport détaillé des points faibles et leçons à revoir ; nouvelle tentative possible après 48 h.
- **Réussite** : grade obtenu, nouveaux clients débloqués sur la carte, **certificat vérifiable** délivré.

### Test de positionnement
« Je connais déjà ce niveau » : 15 questions et un mini-lab, 80 % requis. Il valide d'un coup les leçons du
palier (sans leur XP), pour qu'un profil expérimenté ne perde pas de temps.

## 3. L'Académie (cours)

- Organisée en **modules** rangés par palier et par parcours Fondations (`content/00-fondations/`).
- Chaque module annonce ses **prérequis**, ses **objectifs** et la **compétence** du radar qu'il fait progresser.
- Chaque leçon a une **cible** : l'apprenant voit celles de son grade et du suivant ; les autres sont annoncées
  (« 3 leçons au grade … ») et s'ouvrent au fil des grades. Les règles sont dans `docs/programme/modules-fonctionnels.md`.
- Chaque leçon est courte (10 à 20 min) et se termine par des exercices : QCM de notions, exercices de code
  corrigés automatiquement, petites manipulations dans un lab.
- **70 % de bonnes réponses** pour valider une leçon et débloquer la suivante.
- Sélectionner du texte dans une leçon propose « Ajouter au bloc-notes ».

## 4. Les tickets clients (missions)

Chaque mission est un ticket, comme en support réel :

| Élément | Détail |
|---|---|
| Client | Entreprise fictive avec un secteur, une commune, un interlocuteur, un historique |
| Priorité | P1 (bloquant), P2 (gênant), P3 (amélioration) |
| SLA | Délai indicatif (ex. 25 min pour un P2 de grade 1), chronomètre visible |
| Symptômes | Message du client dans ses mots, captures, extrait de log, utilisateur concerné |
| Lab | Base Odoo dans l'état du client (données, droits, modules sur mesure) |
| Livrable | Correctif + explication au client + test anti-régression (voir `docs/00-vision.md`) |

### Barème d'XP d'un ticket
- XP de base selon priorité et grade (ex. 350 XP pour un P2 de grade 1).
- **Bonus jusqu'à +45 %** : +20 % sans indice, +15 % dans le SLA, +10 % si l'explication client obtient la note maximale.
- Les indices sont progressifs (piste → zone du problème → méthode) ; chacun réduit le bonus.
- Un ticket déjà résolu peut être rejoué pour s'entraîner, sans XP.

## 5. La carte des clients

- Carte **2D (SVG) des communes d'Abidjan** pour le MVP ; une version 3D pourra venir plus tard.
- Chaque commune regroupe des clients d'un secteur typique : distribution à Treichville, industrie à Yopougon,
  banques et assurances au Plateau, logistique portuaire à Vridi, hôtellerie à Grand-Bassam, etc.
- Un client a un **état** : vert (tous ses tickets résolus), orange (tickets ouverts), rouge (P1 en cours),
  grisé (débloqué à un grade supérieur).
- Toutes les entreprises et personnes sont **fictives** ; aucune donnée réelle de client.

## 6. Salle d'entraînement

Exercices courts, générés ou tirés d'une banque, à refaire autant qu'on veut :
- domaines Odoo (écrire le domaine qui renvoie tel ensemble d'enregistrements) ;
- Python (katas liés à Odoo : décorateurs, MRO, compréhension de listes sur des recordsets) ;
- SQL et `EXPLAIN` (lire un plan, choisir l'index) ;
- XPath d'héritage de vues ;
- commandes `odoo-bin`, `psql`, Docker.

**+15 XP** par exercice réussi sans correction, **plafonné à 300 XP par catégorie** : on s'entraîne, on ne
« farme » pas d'XP.

### Instance libre (bac à sable)

Un Odoo 19 Enterprise rempli des données de démonstration, pour essayer un paramétrage sans consigne (comme un
runbot). Ouvert à tout apprenant connecté, sans prérequis ; l'apprenant y est administrateur et peut installer
d'autres applications. **Pas de note ni d'XP.** L'instance s'arrête **40 minutes après son démarrage**, sans
prolongation, avec un avertissement 5 minutes avant ; rien n'est conservé et chaque lancement repart d'une base
neuve. Elle occupe une place de lab et compte comme le lab en cours de l'apprenant.

## 7. Fiches (bibliothèque)

Mémos consultables à tout moment, y compris pendant un lab : ORM et domaines, champs et décorateurs,
vues XML et XPath, sécurité (ACL, règles), `odoo-bin` et `odoo.conf`, `psql` et index, Docker et Compose,
codes HTTP, Git. Une fiche par grade résume l'essentiel attendu à l'entretien.

## 8. Bloc-notes

Bloc-notes personnel (titres, listes, cases à cocher, code), ouvert depuis n'importe quel écran,
enregistré sur le compte, exportable en Markdown et HTML.

## 9. Vitrine et certificats

- Chaque ticket résolu donne une **médaille** au nom de la mission. Le métal dépend de la performance :
  bronze, argent, or, puis rubis, saphir, émeraude et diamant pour les tickets les plus difficiles réussis sans indice.
- **Trophées** pour les accomplissements transverses (ex. « 30 jours de série », « 10 tickets P1 dans le SLA »,
  « premier module publié sur le dépôt de l'apprenant »).
- **Certificat par grade**, avec mention selon le score de l'entretien et un numéro unique ;
  page publique de vérification `/verifier/<numéro>` (nom, grade, date, mention — rien d'autre).

## 10. Classement

- Points : leçons validées, modules terminés, tickets résolus, médailles, entretiens réussis.
- Ligues hebdomadaires par niveau pour que les débutants ne se comparent pas aux experts.
- **Confidentialité** : seuls le pseudo, l'avatar, les points et les récompenses sont visibles des autres,
  jamais le nom ni l'e-mail. Participation facultative.

## 11. Profil et réglages

- Profil : grade, XP, radar de compétences, statistiques, vitrine.
- Réglages : thème (clair, sombre, système), objectif quotidien et heure de rappel, notifications,
  réduction des animations, réinitialisation de la progression (confirmation obligatoire), compte
  (mot de passe, sessions, suppression).

## 12. Mode démo

Visite sans compte : on parcourt la carte, une leçon et un ticket d'exemple en lecture seule.
Rien n'est enregistré et **aucun lab n'est démarré** (les labs coûtent des ressources serveur).

## 13. Communauté et assistant

- Espace de discussion par grade, modéré.
- Assistant IA pendant les leçons et les tickets : il guide par des questions et ne donne jamais la solution
  d'un exercice noté ; son usage pendant un ticket compte comme un indice.

## 14. Règles anti-triche (rappel de la règle 10 du référentiel sécurité)

- Scores, XP et grades sont calculés **uniquement côté serveur**.
- Les correcteurs s'exécutent hors du lab de l'apprenant.
- Les questions d'entretien sont tirées d'une banque large et varient d'un apprenant à l'autre.
