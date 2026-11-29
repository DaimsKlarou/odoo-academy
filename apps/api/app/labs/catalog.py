"""Catalogue des labs, lu depuis content/labs/<identifiant>/lab.yaml.

Règle du programme (docs/programme/modules-fonctionnels.md) : un lab appartient à un seul module.
"""

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import yaml

LAB_ID_PATTERN = re.compile(r"^[a-z]+-(deb|int|ava)-[0-9]+$")
MODULES = (
    "contacts", "crm", "ventes", "achats", "inventaire", "fabrication", "compta",
    "employes", "conges", "presence", "recrutement", "paie", "siteweb",
)  # fmt: skip
NIVEAUX = {"deb": "debutant", "int": "intermediaire", "ava": "avance"}
ODOO_VERSIONS = ("17", "18", "19")


@dataclass(frozen=True)
class Ticket:
    client: str
    commune: str
    interlocuteur: str
    priorite: Literal["P1", "P2", "P3"]
    sla_minutes: int
    message: str


@dataclass(frozen=True)
class LabDefinition:
    id: str
    module: str
    niveau: str
    titre: str
    xp: int
    odoo_modules: tuple[str, ...]
    ticket: Ticket
    objectifs: tuple[str, ...]
    directory: Path
    api_key_users: tuple[str, ...] = field(default_factory=tuple)
    versions: tuple[str, ...] = ODOO_VERSIONS

    def file_for(self, stem: str, version: str) -> Path:
        """Fichier propre à une version s'il existe (ex. check.17.py), sinon le fichier commun (check.py)."""
        specific = self.directory / f"{stem}.{version}.py"
        return specific if specific.is_file() else self.directory / f"{stem}.py"

    def template_name(self, version: str) -> str:
        """Nom de la base modèle : change avec la version, les modules ou le script d'initialisation."""
        digest = hashlib.sha256()
        digest.update(",".join(self.odoo_modules).encode())
        digest.update(self.file_for("seed", version).read_bytes())
        return f"{self.template_prefix(version)}{digest.hexdigest()[:8]}"

    def template_prefix(self, version: str) -> str:
        return f"tpl_{self.id.replace('-', '_')}_v{version}_"


def _load(path: Path) -> LabDefinition:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    lab_id = raw["id"]
    if lab_id != path.parent.name or not LAB_ID_PATTERN.match(lab_id):
        raise ValueError(f"{path}: identifiant invalide ou différent du nom du dossier")
    module, niveau_code, _ = lab_id.split("-")
    if raw["module"] != module or module not in MODULES:
        raise ValueError(f"{path}: le module doit être « {module} » et faire partie du programme")
    if raw["niveau"] != NIVEAUX[niveau_code]:
        raise ValueError(f"{path}: niveau incohérent avec l'identifiant")
    for required in ("seed.py", "check.py"):
        if not (path.parent / required).is_file():
            raise ValueError(f"{path.parent}: fichier {required} manquant")
    versions = tuple(str(v) for v in raw.get("versions", ODOO_VERSIONS))
    if not versions or any(v not in ODOO_VERSIONS for v in versions):
        raise ValueError(f"{path}: versions d'Odoo invalides {versions} (attendu : {', '.join(ODOO_VERSIONS)})")
    ticket = raw["ticket"]
    return LabDefinition(
        id=lab_id,
        module=module,
        niveau=raw["niveau"],
        titre=raw["titre"],
        xp=int(raw["xp"]),
        odoo_modules=tuple(raw["odoo_modules"]),
        ticket=Ticket(
            client=ticket["client"],
            commune=ticket["commune"],
            interlocuteur=ticket["interlocuteur"],
            priorite=ticket["priorite"],
            sla_minutes=int(ticket["sla_minutes"]),
            message=ticket["message"].strip(),
        ),
        objectifs=tuple(raw.get("objectifs", [])),
        directory=path.parent,
        api_key_users=tuple(raw.get("api_key_users", [])),
        versions=versions,
    )


def load_catalog(content_dir: Path) -> dict[str, LabDefinition]:
    labs = {}
    for path in sorted((content_dir / "labs").glob("*/lab.yaml")):
        lab = _load(path)
        labs[lab.id] = lab
    return labs
