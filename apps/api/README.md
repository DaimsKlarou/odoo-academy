# apps/api — API Odoo Academy

FastAPI, SQLAlchemy 2, Alembic, PostgreSQL. Python 3.12, dépendances gérées avec `uv`.

## Démarrer

```bash
cp .env.example .env          # puis renseigner ACADEMY_SECRET_KEY et ACADEMY_DATABASE_URL
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload    # http://localhost:8000/docs
```

## Vérifier

```bash
uv run pytest        # 30 tests : authentification, sécurité, temps actif, série, grades
uv run ruff check .
uv run ruff format --check .
```

Les tests utilisent SQLite en mémoire et une horloge simulée (expiration des jetons, changement de jour).

## Routes

| Méthode | Route | Rôle | CSRF |
|---|---|---|---|
| GET | `/health` | Sonde de santé (base comprise) | — |
| POST | `/auth/register` | Inscription (réponse identique si l'adresse existe déjà) | — |
| POST | `/auth/login` | Connexion : pose les cookies, renvoie le jeton CSRF | — |
| POST | `/auth/refresh` | Rotation de session ; un jeton rejoué révoque toute la session | ✔ |
| POST | `/auth/logout` | Déconnexion | ✔ |
| GET | `/auth/csrf` | Redonne le jeton CSRF après un rechargement de page | — |
| GET | `/me` | Profil | — |
| PATCH | `/me/preferences` | Objectif quotidien (≥ 30 min), fuseau horaire | ✔ |
| GET | `/me/progression` | XP, grade, grade suivant, objectif du jour, série | — |
| POST | `/activity/heartbeat` | Pulsation de temps actif (30 s max, onglets multiples ignorés) | ✔ |
| GET | `/me/activity?days=30` | Historique du temps actif | — |
| GET | `/admin/users` | Liste des comptes (admin, formateur) | — |
| PATCH | `/admin/users/{id}/role` | Changement de rôle (admin, journalisé) | ✔ |

### Labs

| Méthode | Route | Rôle | CSRF |
|---|---|---|---|
| GET | `/labs?module=ventes` | Catalogue des labs d'un module | — |
| POST | `/labs/{id}/sessions` | Démarre un lab en arrière-plan (un seul actif par apprenant) | ✔ |
| GET | `/labs/sessions/current` | Lab en cours : statut, adresse, identifiants du consultant, dernière correction | — |
| POST | `/labs/sessions/{id}/check` | Correction automatique ; XP attribuée une seule fois, bonus de 15 % dans le SLA | ✔ |
| DELETE | `/labs/sessions/{id}` | Arrête le lab et supprime sa base | ✔ |

Infrastructure, image et création de labs : [images/odoo-lab/README.md](../../images/odoo-lab/README.md).
Test réel de bout en bout : `ACADEMY_DOCKER_TESTS=1 uv run pytest tests/test_labs.py -k docker`.

## Sécurité (renvoi au référentiel `docs/securite/regles-securite.md`)

- Mots de passe en Argon2id, vérification à coût constant pour les comptes inconnus (règle 2).
- Cookies `__Host-`, `HttpOnly`, `Secure`, `SameSite=Lax` ; jeton d'accès de 15 min ; jeton de rafraîchissement
  opaque, haché, à usage unique, avec détection de rejeu (règles 1 et 15).
- CSRF par double soumission : en-tête `X-CSRF-Token` comparé au cookie (règle 16).
- 5 échecs de connexion en 15 min → 429, compté en base (fonctionne avec plusieurs workers) (règle 6).
- Entrées strictes : tout champ inconnu est refusé ; XP et grade ne sont jamais modifiables par l'apprenant
  (règles 7 et 10).
- Rôles relus en base à chaque requête (règle 4) ; événements de sécurité journalisés (règle 26).
- En-têtes de sécurité, erreurs 500 sans détail, documentation `/docs` désactivée en production (règles 14 et 20).
- CORS limité aux origines configurées (règle 17).

## Déploiement : à savoir

- **Front et API sur le même site** (`app.<domaine>` et `api.<domaine>`, ou l'API derrière le front via une
  réécriture Next.js) : les cookies `SameSite=Lax` ne partent pas vers un autre site.
- Lancer uvicorn avec `--proxy-headers --forwarded-allow-ips=<ip du proxy>` pour que la limitation par IP
  voie la vraie adresse du client.
