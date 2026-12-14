"""Correction automatique d'un lab.

Chaque lab fournit un fichier check.py qui définit CHECKS, une liste de tuples (code, libellé, fonction).
Chaque fonction reçoit un GradingContext et renvoie (réussi: bool, détail: str). Le correcteur tourne dans
l'API, hors du lab : l'apprenant ne peut ni le lire ni le modifier (règle L5).
"""

import importlib.util
import logging
from collections.abc import Callable
from dataclasses import asdict, dataclass

from app.labs.catalog import LabDefinition
from app.labs.odoo_client import OdooClient

logger = logging.getLogger("academy.labs.grading")


@dataclass
class CheckResult:
    code: str
    label: str
    passed: bool
    detail: str

    def as_dict(self) -> dict:
        return asdict(self)


class WorkspaceFiles:
    """Fichiers de l'espace de code, en lecture seule, tels qu'ils sont dans le conteneur au moment de la correction."""

    def __init__(self, backend, name: str) -> None:
        self._backend = backend
        self._name = name
        self._paths: list[str] | None = None

    def paths(self) -> list[str]:
        if self._paths is None:
            self._paths = [f.path for f in self._backend.workspace_list(self._name)]
        return self._paths

    def exists(self, path: str) -> bool:
        return path in self.paths()

    def read(self, path: str) -> str | None:
        """Contenu du fichier, ou None s'il n'existe pas."""
        data = self._backend.workspace_read(self._name, path)
        return None if data is None else data.decode("utf-8", errors="replace")


class GradingContext:
    """Accès au lab pendant la correction : en administrateur, ou avec les droits réels d'un utilisateur.

    Labs à espace de code : `files` lit les fichiers de l'apprenant, `http` (httpx.Client) appelle le serveur Odoo
    du lab par le proxy, sans session, pour éprouver un contrôleur ou lire un fichier servi.
    """

    def __init__(
        self,
        admin: OdooClient,
        users: dict[str, OdooClient],
        files: WorkspaceFiles | None = None,
        http=None,
    ) -> None:
        self.odoo = admin
        self._users = users
        self.files = files
        self.http = http

    def as_user(self, login: str) -> OdooClient:
        return self._users[login]


Check = tuple[str, str, Callable[[GradingContext], tuple[bool, str]]]


def load_checks(lab: LabDefinition, version: str = "19") -> list[Check]:
    path = lab.file_for("check", version)  # check.17.py s'il existe, sinon check.py
    spec = importlib.util.spec_from_file_location(f"academy_lab_check_{lab.id.replace('-', '_')}_{version}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return list(module.CHECKS)


def run_checks(lab: LabDefinition, context: GradingContext, version: str = "19") -> list[CheckResult]:
    results = []
    for code, label, check in load_checks(lab, version):
        try:
            passed, detail = check(context)
        except Exception:
            # Un correcteur qui plante ne doit jamais donner la réussite, ni exposer de trace à l'apprenant.
            logger.exception("Vérification %s du lab %s en erreur", code, lab.id)
            passed, detail = False, "Vérification impossible pour l'instant : l'état du lab est inattendu."
        results.append(CheckResult(code=code, label=label, passed=bool(passed), detail=detail))
    return results
