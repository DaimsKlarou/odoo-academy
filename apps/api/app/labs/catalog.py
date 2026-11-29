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

    @property
    def template_name(self) -> str:
        """Nom de la base modèle : change dès que les modules ou le script d'initialisation changent."""
        digest = hashlib.sha256()
        digest.update(",".join(self.odoo_modules).encode())
        digest.update((self.directory / "seed.py").read_bytes())
        return f"tpl_{self.id.replace('-', '_')}_{digest.hexdigest()[:8]}"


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
    )


def load_catalog(content_dir: Path) -> dict[str, LabDefinition]:
    labs = {}
    for path in sorted((content_dir / "labs").glob("*/lab.yaml")):
        lab = _load(path)
        labs[lab.id] = lab
    return labs
