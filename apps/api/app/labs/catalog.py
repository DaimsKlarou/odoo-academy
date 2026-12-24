"""Catalogue des labs, lu depuis content/labs/<identifiant>/lab.yaml.

Règle du programme (docs/programme/modules-fonctionnels.md) : un lab appartient à un seul module.
"""

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import yaml

from app.domain.cibles import parse_cible
from app.labs.workspace import Workspace, parse_workspace

# Le module peut contenir des tirets (ex. « api-rest-deb-1 ») : niveau et numéro viennent en dernier.
LAB_ID_PATTERN = re.compile(r"^[a-z]+(-[a-z]+)*-(deb|int|ava)-[0-9]+$")
# Modules fonctionnels : chacun doit avoir son lab débutant, relié à toutes ses leçons (test_labs.py).
MODULES = (
    "contacts", "crm", "ventes", "ventes-avances", "abonnements", "achats", "inventaire", "fabrication", "usine",
    "qualite", "maintenance", "planification", "plm", "compta",
    "employes", "conges", "presence", "recrutement", "paie", "siteweb", "pos", "donnees", "assurance",
    "logistique", "transit",
)  # fmt: skip
# Cours techniques (Fondations, développement, DevOps et sécurité, projet SI) : un lab est facultatif, ajouté
# cours par cours. Les cours sans lab (contrôleurs, OWL, DevOps…) attendent un espace de code et un bac à sable.
MODULES_TECHNIQUES = (
    "architecture", "python", "orm", "postgresql", "api-rest",
    "modules-sur-mesure", "controleurs", "owl", "debogage",
    "devops", "securite", "gestion-projet", "kpi", "analyse", "pilotage",
)  # fmt: skip
NIVEAUX = {"deb": "debutant", "int": "intermediaire", "ava": "avance"}
ODOO_VERSIONS = ("17", "18", "19")
# Instance libre (content/bac-a-sable/instance.yaml) : un Odoo de démonstration pour s'entraîner sans consigne,
# sans note ni XP, arrêté après `sandbox_minutes`. Elle occupe une place de lab comme les autres.
SANDBOX_ID = "bac-a-sable"


@dataclass(frozen=True)
class Ticket:
    client: str
    commune: str
    interlocuteur: str
    priorite: Literal["P1", "P2", "P3"]
    sla_minutes: int
    message: str


@dataclass(frozen=True)
class Adventure:
    ville: int
    points: int
    temps_reference_minutes: int
    detail: int  # 1 = symptôme et module indiqués … 4 = dossier client complet, aucune piste
    problemes: int
    indices: tuple[str, ...]
    explication: str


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
    # Défis du mode Aventure : le scénario (anomalies à trouver) est injecté par l'API au démarrage, sur une
    # base saine partagée par jeu de modules. `kind == "lab"` pour les labs de formation.
    kind: str = "lab"
    cible: int = 1  # niveau du grade préparé (domain/cibles.py) ; sans effet pour l'aventure et l'instance libre
    # "shell" : base modèle propre au lab ; "rpc" : base saine partagée + seed par API ; "aucun" : modules seuls
    seed_mode: str = "shell"
    demo: bool = False  # données de démonstration d'Odoo dans la base modèle (instance libre)
    pre_script: Path | None = None  # exécuté dans odoo shell après la base, avant les applications
    base_script: Path | None = None  # profil partagé (mode rpc) : données saines communes, exécutées dans odoo shell
    aventure: "Adventure | None" = None
    # Espace de code : le lab demande d'écrire un module (éditeur, bouton « Appliquer »), voir labs/workspace.py.
    workspace: Workspace | None = None

    def file_for(self, stem: str, version: str) -> Path:
        """Fichier propre à une version s'il existe (ex. check.17.py), sinon le fichier commun (check.py)."""
        specific = self.directory / f"{stem}.{version}.py"
        return specific if specific.is_file() else self.directory / f"{stem}.py"

    def template_name(self, version: str) -> str:
        """Nom de la base modèle : change avec la version, les modules ou le script d'initialisation."""
        digest = hashlib.sha256()
        digest.update(",".join(self.odoo_modules).encode())
        if self.seed_mode == "shell":
            digest.update(self.file_for("seed", version).read_bytes())
        elif self.base_script is not None:
            digest.update(self.base_script.read_bytes())
        if self.demo:  # ajouté seulement ici : les bases modèles des labs existants gardent leur nom
            digest.update(b"demo")
        if self.pre_script is not None:
            digest.update(self.pre_script.read_bytes())
        digest.update(b"lang:fr_FR")  # bases modèles avec les traductions françaises (langue des labs)
        return f"{self.template_prefix(version)}{digest.hexdigest()[:8]}"

    def template_prefix(self, version: str) -> str:
        if self.seed_mode == "rpc":
            # Base saine partagée par tous les défis qui installent les mêmes modules.
            key = ",".join(sorted(self.odoo_modules)) + (self.base_script.parent.name if self.base_script else "")
            return f"tpl_base_{hashlib.sha256(key.encode()).hexdigest()[:8]}_v{version}_"
        return f"tpl_{self.id.replace('-', '_')}_v{version}_"


def _load(path: Path) -> LabDefinition:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    lab_id = raw["id"]
    if lab_id != path.parent.name or not LAB_ID_PATTERN.match(lab_id):
        raise ValueError(f"{path}: identifiant invalide ou différent du nom du dossier")
    module, niveau_code, _ = lab_id.rsplit("-", 2)
    if raw["module"] != module or module not in (*MODULES, *MODULES_TECHNIQUES):
        raise ValueError(f"{path}: le module doit être « {module} » et faire partie du programme")
    if raw["niveau"] != NIVEAUX[niveau_code]:
        raise ValueError(f"{path}: niveau incohérent avec l'identifiant")
    profile_name = raw.get("profil")
    required_files = ("seed.py", "check.py", "solve.py") if profile_name else ("seed.py", "check.py")
    for required in required_files:
        if not (path.parent / required).is_file():
            raise ValueError(f"{path.parent}: fichier {required} manquant")
    profile_dir = path.parents[2] / "aventure" / "profils" / profile_name if profile_name else None
    if profile_dir is not None:
        if not (profile_dir / "profil.yaml").is_file() or not (profile_dir / "base.py").is_file():
            raise ValueError(f"{path}: profil {profile_name} introuvable")
        modules_of_profile = tuple(
            yaml.safe_load((profile_dir / "profil.yaml").read_text(encoding="utf-8"))["odoo_modules"]
        )
    versions = tuple(str(v) for v in raw.get("versions", ["19"] if profile_name else ODOO_VERSIONS))
    if not versions or any(v not in ODOO_VERSIONS for v in versions):
        raise ValueError(f"{path}: versions d'Odoo invalides {versions} (attendu : {', '.join(ODOO_VERSIONS)})")
    ticket = raw["ticket"]
    return LabDefinition(
        id=lab_id,
        module=module,
        niveau=raw["niveau"],
        titre=raw["titre"],
        xp=int(raw["xp"]),
        odoo_modules=modules_of_profile if profile_dir is not None else tuple(raw["odoo_modules"]),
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
        cible=parse_cible(raw, path),
        # Lab de formation en mode « profil » : base saine partagée + scénario injecté par API (comme l'aventure).
        seed_mode="rpc" if profile_dir is not None else "shell",
        base_script=profile_dir / "base.py" if profile_dir is not None else None,
        workspace=_workspace(raw, path),
    )


def _workspace(raw: dict, path: Path) -> Workspace | None:
    if "workspace" not in raw:
        return None
    try:
        return parse_workspace(raw["workspace"], path.parent)
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc


def load_catalog(content_dir: Path) -> dict[str, LabDefinition]:
    labs = {}
    for path in sorted((content_dir / "labs").glob("*/lab.yaml")):
        lab = _load(path)
        labs[lab.id] = lab
    return labs


def load_sandbox(content_dir: Path) -> LabDefinition | None:
    """Instance libre, ou None si le contenu n'en définit pas (bases de test, déploiement sans bac à sable).

    Elle réutilise LabDefinition pour passer par la même file, les mêmes places et le même nettoyage que les labs :
    le message du « ticket » porte sa présentation et les objectifs la liste de ses applications.
    """
    path = content_dir / SANDBOX_ID / "instance.yaml"
    if not path.is_file():
        return None
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    version = str(raw.get("version", "19"))
    if version not in ODOO_VERSIONS:
        raise ValueError(f"{path}: version d'Odoo invalide {version}")
    modules = tuple(raw["odoo_modules"])
    if not modules or any(not re.fullmatch(r"[a-z0-9_]+", name) for name in modules):
        raise ValueError(f"{path}: liste de modules invalide")
    return LabDefinition(
        id=SANDBOX_ID,
        module=SANDBOX_ID,
        niveau="libre",
        titre=raw["titre"],
        xp=0,
        odoo_modules=modules,
        ticket=Ticket(
            client=raw["titre"],
            commune="",
            interlocuteur="",
            priorite="P3",
            sla_minutes=0,
            message=raw["description"].strip(),
        ),
        objectifs=tuple(raw.get("applications", [])),
        directory=path.parent,
        versions=(version,),
        kind=SANDBOX_ID,
        seed_mode="aucun",
        demo=bool(raw.get("donnees_demo", True)),
        pre_script=path.parent / raw["preparation"] if raw.get("preparation") else None,
    )


AVENTURE_ID_PATTERN = re.compile(r"^v(0[1-9]|10)-m(0[1-9]|10)$")


def _load_adventure_lab(path: Path) -> LabDefinition:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    code = raw["id"]
    if code != path.parent.name or not AVENTURE_ID_PATTERN.match(code):
        raise ValueError(f"{path}: identifiant invalide (attendu vNN-mNN, comme le dossier)")
    for required in ("seed.py", "check.py", "solve.py"):
        if not (path.parent / required).is_file():
            raise ValueError(f"{path.parent}: fichier {required} manquant")
    versions = tuple(str(v) for v in raw.get("versions", ["19"]))
    if not versions or any(v not in ODOO_VERSIONS for v in versions):
        raise ValueError(f"{path}: versions d'Odoo invalides {versions}")
    profile_dir = path.parents[2] / "profils" / raw["profil"]
    profile = yaml.safe_load((profile_dir / "profil.yaml").read_text(encoding="utf-8"))
    if not (profile_dir / "base.py").is_file():
        raise ValueError(f"{profile_dir}: base.py manquant")
    ticket = raw["ticket"]
    detail = int(raw["detail"])
    if not 1 <= detail <= 4:
        raise ValueError(f"{path}: detail doit valoir 1 à 4")
    return LabDefinition(
        id=code,
        module="aventure",
        niveau=raw["niveau"],
        titre=raw["titre"],
        xp=0,
        odoo_modules=tuple(profile["odoo_modules"]),
        ticket=Ticket(
            client=ticket["client"],
            commune=ticket["commune"],
            interlocuteur=ticket["interlocuteur"],
            priorite=ticket["priorite"],
            sla_minutes=int(raw["temps_reference_minutes"]),
            message=ticket["message"].strip(),
        ),
        objectifs=(),  # une aventure n'annonce pas d'objectifs : c'est à l'aventurier d'enquêter
        directory=path.parent,
        api_key_users=tuple(raw.get("api_key_users", [])),
        versions=versions,
        kind="aventure",
        seed_mode="rpc",
        base_script=profile_dir / "base.py",
        aventure=Adventure(
            ville=int(raw["ville"]),
            points=int(raw["points"]),
            temps_reference_minutes=int(raw["temps_reference_minutes"]),
            detail=detail,
            problemes=int(raw["problemes"]),
            indices=tuple(raw.get("indices", [])),
            explication=raw["explication"].strip(),
        ),
    )


def load_adventure_labs(content_dir: Path) -> dict[str, LabDefinition]:
    labs = {}
    for path in sorted((content_dir / "aventure" / "defis").glob("*/defi.yaml")):
        # `actif: false` : défi conservé (déjà prouvé) mais retiré de l'Aventure, remplacé par une étude de cas.
        if yaml.safe_load(path.read_text(encoding="utf-8")).get("actif", True) is False:
            continue
        lab = _load_adventure_lab(path)
        labs[lab.id] = lab
    return labs
