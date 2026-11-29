# Orientation et versions d'Odoo

Un apprenant se forme sur **une version d'Odoo** (17, 18 ou 19) : celle de la certification qu'il prépare
ou celle de l'entreprise qu'il vise. Un futur certifié Odoo 19 ne s'entraîne pas sur Odoo 17, et inversement.

Code : `apps/api/app/domain/parcours.py` (règles), `apps/api/app/routers/onboarding.py` (API),
`apps/web/src/app/bienvenue/page.tsx` (questionnaire).

## 1. Le questionnaire (`/bienvenue`)

Proposé juste après l'inscription ; modifiable à tout moment. Tant qu'il n'est pas rempli, la page des labs
y renvoie.

| Question | Réponses |
|---|---|
| Version d'Odoo | 17, 18, 19, « je ne sais pas » (→ 19, la plus récente) |
| Objectif | Certification, reconversion, montée en compétence dans son poste, projet de son entreprise |
| Poste visé | Consultant fonctionnel, développeur, ingénieur DevOps, responsable SI / architecte |
| Niveau actuel | Odoo, Python, SQL, Linux : aucun, débutant, intermédiaire, avancé |
| Secteur | Distribution, industrie, BTP, services, commerce en ligne, autre |
| Modules prioritaires | Facultatif, parmi les 13 modules du programme |
| Temps par jour | 30 min minimum : devient l'objectif quotidien (`notifications-progression.md`) |

## 2. Le parcours recommandé (`GET /me/parcours`)

- **Version** : celle choisie, ou la plus récente à défaut (avec l'explication).
- **Modules** : les modules prioritaires d'abord (ou, sans choix, ceux du secteur), **chacun précédé de ses
  prérequis** (`docs/programme/modules-fonctionnels.md`), puis le reste du programme.
- **Fondations techniques** selon le poste :

| Poste | Fondations | Grade visé |
|---|---|---|
| Consultant fonctionnel | F1 Architecture, F6 Enjeux et limites, F2 Python | 4 · Consultant-développeur confirmé |
| Développeur | F1, F2 Python, F4 ORM, F3 API, F5 PostgreSQL | 5 · Expert technique |
| DevOps | F1, F5 PostgreSQL, F2, F3 | 6 · Ingénieur DevOps Odoo |
| Responsable SI | F1, F6, F3, F4, F5 | 7 · Responsable SI / architecte |

- **Conseils** : test de positionnement si Odoo est déjà connu ; Python d'abord pour les profils techniques
  qui débutent ; Linux et Docker avant le palier DevOps ; pour une certification, rester sur une seule version.

## 3. Les labs par version

- `lab.yaml` déclare les versions où le lab existe : `versions: [17, 18, 19]`.
- Si Odoo se comporte différemment selon la version, le lab fournit un fichier propre à cette version :
  `seed.17.py`, `check.18.py`… ; à défaut, le fichier commun (`seed.py`, `check.py`) est utilisé.
- Le catalogue (`GET /labs`) ne montre que les labs de la version de l'apprenant ; chaque session démarre sur
  l'image de cette version (`academy/odoo-lab:17e`, `18e`, `19e`) et retient sa version.
- La correction utilise l'API **JSON-2** en Odoo 19 et l'API **JSON-RPC** en 17 et 18 (JSON-2 n'existe qu'à
  partir de la 19) : les correcteurs `check.py` sont les mêmes.
- L'XP d'un lab est gagnée **une fois par version** : réussir le lab Ventes en 17 puis en 19 rapporte deux fois.

## 4. Certification

La certification officielle est délivrée par Odoo S.A., sur une version précise. Odoo Academy y prépare ; les
certificats de grade d'Odoo Academy (`mecaniques.md`, §9) indiquent la version d'Odoo sur laquelle l'entretien
a été passé.
