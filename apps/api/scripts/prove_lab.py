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

Labs à espace de code (bloc `workspace:` du lab.yaml) : `solve.py` définit `FILES` (chemin → contenu) au lieu de
`solve(odoo)` (ou en plus). La preuve passe alors par les mêmes méthodes que l'apprenant : fichiers de départ en
place ; un code cassé (`BROKEN` du solve.py, sinon une erreur de syntaxe dans le premier fichier Python hors
manifeste) doit être refusé avec des erreurs lisibles et SANS toucher au serveur ; le bon code s'installe et Odoo
redémarre ; après une mise en veille puis une reprise, les fichiers et le serveur sont intacts. Le correcteur
reçoit en plus `ctx.files` (fichiers de l'apprenant) et `ctx.http` (requêtes HTTP vers le serveur du lab).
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
from app.labs import workspace  # noqa: E402
from app.labs.catalog import load_catalog  # noqa: E402
from app.labs.docker_backend import DockerLabBackend  # noqa: E402
from app.labs.grading import GradingContext, WorkspaceFiles, run_checks  # noqa: E402


def _show(title: str, results) -> None:
    print(f"\n{title}")
    for r in results:
        print(f"  {'OK ' if r.passed else 'KO '} {r.code:<14} {r.label} — {r.detail}")


def _server_answers(backend: DockerLabBackend, name: str) -> bool:
    with backend.http(name) as http:
        return http.get("/web/login").status_code == 200


UNBREAKABLE = ("__init__.py", "__manifest__.py")


def _prove_workspace(backend: DockerLabBackend, lab, name: str, version: str, solution) -> bool:
    """Espace de code : la solution (`FILES`, chemin → contenu) passe par les mêmes méthodes que l'apprenant.

    Contrôles du moteur : un code cassé est refusé SANS toucher au serveur (qui répond toujours), les erreurs
    arrivent lisibles, puis le bon code s'installe et Odoo redémarre.
    """
    files = getattr(solution, "FILES", None)
    if not files:
        print("ERREUR : solve.py d'un lab à espace de code doit définir FILES (chemin → contenu)")
        return False
    modules = lab.workspace.modules
    started = {f.path for f in backend.workspace_list(name)}
    expected = set(workspace.load_starter(lab.workspace.starter_dir, modules)) if lab.workspace.starter_dir else set()
    print(f"\nESPACE DE CODE : {len(started)} fichier(s) de départ en place")
    if started != expected:
        print(f"ERREUR : fichiers de départ attendus {sorted(expected)}, trouvés {sorted(started)}")
        return False

    # Sabotage : `BROKEN` (chemin → contenu) du solve.py, sinon une erreur de syntaxe dans le premier fichier Python
    # de la solution (jamais le manifeste ni un __init__, qui ne prouveraient rien).
    sabotage = getattr(solution, "BROKEN", None)
    if sabotage is None:
        target = next((p for p in sorted(files) if p.endswith(".py") and not p.endswith(UNBREAKABLE)), None)
        sabotage = {target: "def casse(:\n    pass\n"} if target else {}  # erreur de syntaxe volontaire
    if sabotage:
        originals = {path: backend.workspace_read(name, path) for path in sabotage}
        for path, content in sabotage.items():
            backend.workspace_write(name, path, workspace.encode_content(content))
        broken = backend.workspace_apply(name, modules, version)
        print(f"  code cassé : ok={broken.ok} — {broken.summary}")
        for line in broken.output[-8:]:
            print(f"    {line[:160]}")
        if broken.ok or not broken.output or not _server_answers(backend, name):
            print("ERREUR : un code cassé doit être refusé, expliqué, et le serveur doit rester disponible")
            return False
        for path, original in originals.items():  # le sabotage ne doit pas survivre à l'essai
            if original is not None:
                backend.workspace_write(name, path, original)
            else:
                backend.workspace_delete(name, path)

    for path, content in files.items():
        backend.workspace_write(name, path, workspace.encode_content(content))
    applied = backend.workspace_apply(name, modules, version)
    print(f"  bon code : ok={applied.ok} en {applied.seconds} s — {applied.summary}")
    for line in applied.output[:6]:
        print(f"    {line[:160]}")
    if not applied.ok or not _server_answers(backend, name):
        print("ERREUR : le bon code doit s'installer et le serveur répondre après redémarrage")
        return False

    # Mise en veille puis reprise : le travail de l'apprenant (fichiers) et le module installé doivent survivre.
    backend.hibernate(name)
    if not backend.ensure_running(name) or not _server_answers(backend, name):
        print("ERREUR : le lab doit redémarrer après une mise en veille")
        return False
    after_sleep = {f.path for f in backend.workspace_list(name)}
    lost = sorted(set(files) - after_sleep)
    if lost:
        print(f"ERREUR : fichiers perdus à la mise en veille : {lost}")
        return False
    print(f"  mise en veille puis reprise : {len(after_sleep)} fichier(s) conservés, Odoo répond")
    return True


def prove(code: str, version: str, keep_logs: bool, lang: str = "fr_FR") -> bool:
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
    started = backend.start(lab, name, version, on_phase=lambda p: print(f"  … {p}"), lang=lang)
    print(f"Lab prêt en {time.monotonic() - started_at:.0f} s : {started.url}")
    ok = False
    clients = []
    try:
        keys = started.secrets["api_keys"]
        # Comme le service : le correcteur (et solve.py, qui joue l'apprenant) travaille dans la langue du lab.
        admin = backend.client(name, keys["__admin__"], version, lang=lang)
        users = {
            login: backend.client(name, key, version, login, lang=lang)
            for login, key in keys.items()
            if login != "__admin__"
        }
        clients = [admin, *users.values()]
        files = WorkspaceFiles(backend, name) if lab.workspace else None
        http = backend.http(name) if lab.workspace else None
        if http is not None:
            clients.append(http)
        ctx = GradingContext(admin, users, files=files, http=http)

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
        if lab.workspace is not None and not _prove_workspace(backend, lab, name, version, module):
            return False
        if hasattr(module, "solve"):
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
    parser.add_argument("--lang", default="fr_FR", choices=["fr_FR", "en_US"], help="langue Odoo de l'apprenant")
    parser.add_argument("--logs", action="store_true", help="affiche la fin du journal Odoo en cas d'échec avant")
    args = parser.parse_args()
    results = [prove(code, args.version, args.logs, args.lang) for code in args.code]
    sys.exit(0 if all(results) else 1)
