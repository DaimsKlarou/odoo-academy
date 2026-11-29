# Odoo Academy

Plateforme web (PWA) pour former de A à Z des experts Odoo : du paramétrage fonctionnel au développement
sur mesure, au débogage, à l'analyse de données, jusqu'au rôle de responsable des systèmes d'information
(hébergement Docker/Kubernetes, DevOps, supervision, sécurité, mise en production).

Tout se passe dans l'application : chaque exercice pratique ouvre une vraie instance Odoo isolée,
avec terminal, éditeur de code et correction automatique.

## Documentation

- [Vision et programme](docs/00-vision.md)
- [Référentiel sécurité (27 règles + règles des labs)](docs/securite/regles-securite.md)
- [Checklist avant mise en production](docs/securite/checklist-lancement.md)
- [Modèle de rapport d'audit](docs/securite/modele-rapport-audit.md)
- [Serveurs et hébergement](docs/infra/serveurs.md)

## Structure prévue

```
apps/web/               PWA Next.js (parcours, labs, terminal, éditeur, back-office)
apps/api/               API FastAPI (auth, progression, temps actif ; à venir : correction, terminal) — voir apps/api/README.md
services/orchestrator/  Création et arrêt des labs (Docker, puis Kubernetes)
services/mock-thirdparty/  Faux services tiers pour les exercices d'API
images/odoo-lab/        Images Odoo 19 des labs
content/                Paliers et exercices (énoncé, lab.yaml, check.py, données, modules)
graders/                Bibliothèque de correction (RPC, scénarios, tests, infra)
deploy/                 docker-compose (dev), Helm (prod)
docs/
```

## Sécurité du dépôt

Avant le premier commit, installer les hooks :

```bash
pip install pre-commit && pre-commit install
```

Ne jamais commiter de `.env`, de dump de base ni de clé. Voir les règles 19 et 22.
