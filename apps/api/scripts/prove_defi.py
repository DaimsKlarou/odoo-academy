"""Preuve d'un défi d'aventure sur une vraie instance Odoo (Docker) : le correcteur doit échouer avant la
correction et réussir après.

    cd apps/api && uv run --env-file .env python scripts/prove_defi.py v01-m01 [--version 19]

Étapes : démarrage du lab (base saine partagée + seed par API), vérification AVANT (tous les problèmes en
échec, protections intactes), exécution de solve.py (la bonne correction), vérification APRÈS (tout réussi),
puis arrêt du lab. Code de sortie 0 si la preuve est faite.
"""

import argparse
import importlib.util
import logging
import secrets
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import aventure  # noqa: E402
from app.config import Settings  # noqa: E402
from app.labs.catalog import load_adventure_labs, load_catalog  # noqa: E402
from app.labs.docker_backend import DockerLabBackend  # noqa: E402
from app.labs.grading import GradingContext, run_checks  # noqa: E402


def _show(title: str, results) -> None:
    print(f"\n{title}")
    for r in results:
        print(f"  {'OK ' if r.passed else 'KO '} {r.code:<12} {r.label} — {r.detail}")


def prove(code: str, version: str, lang: str = "fr_FR") -> bool:
    settings = Settings()
    labs = {**load_catalog(settings.content_dir), **load_adventure_labs(settings.content_dir)}
    if code not in labs:
        print(f"Défi inconnu : {code} (disponibles : {', '.join(sorted(labs)) or 'aucun'})")
        return False
    lab = labs[code]
    if version not in lab.versions:
        print(f"{code} n'existe pas en Odoo {version} (versions : {', '.join(lab.versions)})")
        return False

    backend = DockerLabBackend(settings)
    name = f"lab_{secrets.token_hex(5)}"
    started_at = time.monotonic()
    started = backend.start(lab, name, version, on_phase=lambda p: print(f"  … {p}"), lang=lang)
    print(f"Lab prêt en {time.monotonic() - started_at:.0f} s : {started.url}")
    ok = False
    try:
        keys = started.secrets["api_keys"]
        # Comme le service : le correcteur (et solve.py, qui joue l'apprenant) travaille dans la langue du lab.
        admin = backend.client(name, keys["__admin__"], version, lang=lang)
        # Comme le service : un client par utilisateur déclaré (api_key_users), pour corriger avec ses droits réels.
        users = {u: backend.client(name, key, version, u, lang=lang) for u, key in keys.items() if u != "__admin__"}
        ctx = GradingContext(admin, users)

        before = run_checks(lab, ctx, version)
        _show("AVANT correction (les problèmes doivent échouer)", before)
        problems, guards = aventure.split_results(before)
        if lab.aventure is not None and len(problems) != lab.aventure.problemes:
            print(f"ERREUR : {len(problems)} vérification(s) de problème, {lab.aventure.problemes} annoncée(s)")
            return False
        if any(p.passed for p in problems):
            print("ERREUR : une vérification de problème réussit avant toute correction")
            return False
        if any(not g.passed for g in guards):
            print("ERREUR : une protection échoue avant toute correction")
            return False

        spec = importlib.util.spec_from_file_location(f"solve_{code}", lab.file_for("solve", version))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.solve(admin)

        after = run_checks(lab, ctx, version)
        _show("APRÈS correction (tout doit réussir)", after)
        ok = all(r.passed for r in after)
        if ok:
            full = (
                aventure.compute_score(
                    lab.aventure.points, len(problems), len(problems), 0, lab.aventure.temps_reference_minutes, 0, False
                )
                if lab.aventure
                else f"{lab.xp} XP"
            )
            print(f"\nPREUVE FAITE : {code} (Odoo {version}) — score maximal {full}")
        else:
            print(f"\nPREUVE ÉCHOUÉE : {code} (Odoo {version})")
        admin.close()
    finally:
        backend.stop(name)
    return ok


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    parser = argparse.ArgumentParser()
    parser.add_argument("code", nargs="+")
    parser.add_argument("--version", default="19")
    parser.add_argument("--lang", default="fr_FR", choices=["fr_FR", "en_US"], help="langue Odoo de l'apprenant")
    args = parser.parse_args()
    results = [prove(code, args.version, args.lang) for code in args.code]
    sys.exit(0 if all(results) else 1)
