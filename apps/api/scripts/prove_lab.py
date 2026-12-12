"""Preuve d'un lab de formation sur une vraie instance Odoo (Docker) : le correcteur doit échouer avant la
correction et réussir après.

    cd apps/api && uv run python scripts/prove_lab.py securite-deb-1 [--version 19] [--logs]

(Sans `--env-file` : les réglages lisent déjà `.env`, et `uv` y comprendrait mal la liste `allowed_origins`.)

Étapes : démarrage du lab (base modèle + état initial du client), vérification AVANT (toute vérification dont le
code ne commence pas par « garde- » doit échouer ; les « garde- » protègent contre les corrections destructrices
et doivent réussir), exécution de solve.py (`solve(odoo)` reçoit le client administrateur), vérification APRÈS
(tout doit réussir), puis arrêt du lab. Code de sortie 0 si la preuve est faite.

Le correcteur reçoit aussi les clients des utilisateurs déclarés dans `api_key_users` (ctx.as_user), comme en
production : un lab peut ainsi vérifier ce qu'un vendeur voit réellement.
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

from app.config import Settings  # noqa: E402
from app.labs.catalog import load_catalog  # noqa: E402
from app.labs.docker_backend import DockerLabBackend  # noqa: E402
from app.labs.grading import GradingContext, run_checks  # noqa: E402


def _show(title: str, results) -> None:
    print(f"\n{title}")
    for r in results:
        print(f"  {'OK ' if r.passed else 'KO '} {r.code:<14} {r.label} — {r.detail}")


def prove(code: str, version: str, keep_logs: bool) -> bool:
    settings = Settings()
    labs = load_catalog(settings.content_dir)
    if code not in labs:
        print(f"Lab inconnu : {code} (disponibles : {', '.join(sorted(labs)) or 'aucun'})")
        return False
    lab = labs[code]
    if version not in lab.versions:
        print(f"{code} n'existe pas en Odoo {version} (versions : {', '.join(lab.versions)})")
        return False
    solve_path = lab.file_for("solve", version)
    if not solve_path.is_file():
        print(f"{solve_path} manquant : la preuve exige une solution automatique (solve.py)")
        return False

    backend = DockerLabBackend(settings)
    name = f"lab_{secrets.token_hex(5)}"
    started_at = time.monotonic()
    started = backend.start(lab, name, version, on_phase=lambda p: print(f"  … {p}"))
    print(f"Lab prêt en {time.monotonic() - started_at:.0f} s : {started.url}")
    ok = False
    clients = []
    try:
        keys = started.secrets["api_keys"]
        admin = backend.client(name, keys["__admin__"], version)
        users = {
            login: backend.client(name, key, version, login) for login, key in keys.items() if login != "__admin__"
        }
        clients = [admin, *users.values()]
        ctx = GradingContext(admin, users)

        before = run_checks(lab, ctx, version)
        _show("AVANT correction (seules les « garde- » doivent réussir)", before)
        if keep_logs:
            # Ce que l'apprenant lira dans le terminal du poste de travail (journal du serveur Odoo du lab).
            lines = backend.logs(name, 400)
            errors = [line for line in lines if any(k in line for k in ("ERROR", "Traceback", "Error:"))]
            print("\nJOURNAL — erreurs vues par l'apprenant :")
            print("\n".join(f"  {line[:170]}" for line in errors[-14:]) or "  (aucune erreur dans le journal)")
        wrong = [r for r in before if r.passed != r.code.startswith("garde-")]
        if wrong:
            print("ERREUR : " + ", ".join(r.code for r in wrong) + " ne se comporte pas comme attendu avant correction")
            if keep_logs:
                print("\n".join(backend.logs(name, 60)))
            return False

        spec = importlib.util.spec_from_file_location(f"solve_{code.replace('-', '_')}", solve_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.solve(admin)

        after = run_checks(lab, ctx, version)
        _show("APRÈS correction (tout doit réussir)", after)
        ok = all(r.passed for r in after)
        print(f"\n{'PREUVE FAITE' if ok else 'PREUVE ÉCHOUÉE'} : {code} (Odoo {version}) — {lab.xp} XP")
    finally:
        for client in clients:
            client.close()
        backend.stop(name)
    return ok


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    parser = argparse.ArgumentParser()
    parser.add_argument("code", nargs="+")
    parser.add_argument("--version", default="19")
    parser.add_argument("--logs", action="store_true", help="affiche la fin du journal Odoo en cas d'échec avant")
    args = parser.parse_args()
    results = [prove(code, args.version, args.logs) for code in args.code]
    sys.exit(0 if all(results) else 1)
