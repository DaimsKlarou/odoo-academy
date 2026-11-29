# Labs Odoo : image, infrastructure et démarrage

Chaque lab est une vraie instance **Odoo 19 Enterprise** dans un conteneur Docker, avec sa propre base
PostgreSQL et son propre rôle PostgreSQL. Même fonctionnement en local (Colima) et sur la VM Oracle.

> **Image privée** : elle contient le code Odoo Enterprise. Ne jamais la pousser sur un registre public.

## 1. Prérequis (Mac)

```bash
brew install colima docker docker-compose docker-buildx kubectl kind helm
colima start --cpu 4 --memory 4 --disk 40 --vm-type vz --mount-type virtiofs
```

Déclarer les plugins Docker dans `~/.docker/config.json` : `"cliPluginsExtraDirs": ["/opt/homebrew/lib/docker/cli-plugins"]`.

## 2. Construire l'image

Une image par version enseignée (17, 18, 19) :

```bash
bash images/odoo-lab/prepare-src.sh <sources Odoo <V> Enterprise> <dossier de travail hors dépôt>
docker buildx build --load --build-arg ODOO_VERSION=<V> -t academy/odoo-lab:<V>e \
  --build-context odoo_src=<dossier de travail> images/odoo-lab
docker builder prune -f   # libère le cache de construction (plusieurs Go)
```

Sources utilisées en local : 17 → `work/odoo17/addons_enterprise`, 18 → `work/odoo18/odoo-18.0+e.20260713`,
19 → `work/odoo19/odoo_19_enterprise_last_version_12_07_2026`. Compter ~3,5 Go par image.

`prepare-src.sh` allège les sources (2 Go → ~460 Mo) : français uniquement, localisations Côte d'Ivoire,
SYSCOHADA et France, sans les tests internes d'Odoo.

## 3. Démarrer l'infrastructure des labs

```bash
docker compose -f deploy/labs/docker-compose.yml --env-file apps/api/.env up -d
```

- `academy-labs-db` : PostgreSQL 17 réservé aux labs, joignable uniquement depuis le réseau interne.
- `academy-labs-proxy` : Caddy ; chaque lab est accessible sur `http://<session>.labs.localhost:8090`.
- Réseau `academy-labs` **interne** : les labs n'ont pas accès à Internet (règle L2).

Variables nécessaires dans `apps/api/.env` : `ACADEMY_LABS_DB_PASSWORD`, `ACADEMY_DOCKER_HOST`
(`unix:///Users/<moi>/.colima/default/docker.sock` avec Colima).

## 4. Préparer les bases modèles

```bash
cd apps/api && uv run python -m app.labs.warmup
```

À lancer à chaque déploiement : la base modèle d'un lab avec la comptabilité met ~5 min à se construire,
ensuite chaque session démarre en ~30 s.

## 5. Créer un lab

Un dossier `content/labs/<module>-<niveau>-<n>/` avec :
- `lab.yaml` : module, niveau, ticket client, objectifs, XP, modules Odoo à installer ;
- `seed.py` : état initial du client, exécuté une fois dans `odoo shell` (données fictives uniquement) ;
- `check.py` : liste `CHECKS` de vérifications `(code, libellé, fonction)` ; chaque fonction reçoit l'accès
  JSON-2 au lab (`ctx.odoo`, ou `ctx.as_user(login)` pour tester avec les droits réels d'un utilisateur).

Règle : un lab appartient à un seul module (`docs/programme/modules-fonctionnels.md`).
Valider un nouveau lab avec un test qui le résout réellement (voir `tests/test_labs.py`, test Docker).

## Limites en local

- 8 Go de RAM sur le Mac : 3 labs simultanés au maximum (`ACADEMY_LABS_MAX_ACTIVE`).
- L'isolation gVisor (règle L1) n'existe que sous Linux : elle sera activée sur la VM Oracle.
