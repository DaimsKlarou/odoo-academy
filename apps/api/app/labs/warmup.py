"""Construit à l'avance les bases modèles de tous les labs (à lancer au déploiement).

Sans préchauffage, le premier apprenant qui démarre un lab attend la construction de sa base modèle
(jusqu'à 5 minutes pour un lab avec la comptabilité). Ensuite, chaque session démarre en ~30 secondes.

Usage (depuis apps/api) : uv run python -m app.labs.warmup [identifiant ...]
"""

import logging
import sys
import time

from app.config import Settings
from app.labs.catalog import load_catalog
from app.labs.docker_backend import DockerLabBackend


def main(lab_ids: list[str]) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    settings = Settings()
    catalog = load_catalog(settings.content_dir)
    backend = DockerLabBackend(settings)
    for lab_id in lab_ids or list(catalog):
        for version in catalog[lab_id].versions:
            start = time.monotonic()
            template = backend.ensure_template(catalog[lab_id], version)
            logging.info("%s · Odoo %s prêt (%s) en %.0f s", lab_id, version, template, time.monotonic() - start)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
