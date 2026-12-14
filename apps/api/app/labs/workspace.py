"""Espace de code d'un lab : les fichiers du module que l'apprenant écrit dans le conteneur de son lab.

Les fichiers vivent dans /mnt/extra-addons, le dossier de modules supplémentaires d'Odoo. Ce module regroupe
les règles qui ne dépendent pas de Docker (donc testables sans lui) : validation des chemins et des contenus,
limites, archive tar envoyée au conteneur, résumé de la sortie d'Odoo montré à l'apprenant.

Règles de sécurité (docs/securite/regles-securite.md, espace de code) :
- seuls des chemins relatifs et simples sont acceptés : pas de « .. », pas de chemin absolu, pas de fichier
  caché, pas de lien symbolique, un dossier de module en premier niveau ;
- extensions en liste blanche, tailles et nombre de fichiers plafonnés ;
- les fichiers sont écrits par l'API (jamais par un chemin fourni tel quel à un shell) avec le propriétaire
  de l'image Odoo ; le code de l'apprenant ne s'exécute que dans le conteneur du lab (sans Internet).
"""

import io
import re
import tarfile
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

ROOT = "/mnt/extra-addons"
# Utilisateur « odoo » de l'image des labs (uid 100, gid 101) : il doit pouvoir relire et modifier les fichiers.
OWNER_UID = 100
OWNER_GID = 101

ALLOWED_EXTENSIONS = frozenset({".py", ".xml", ".csv", ".js", ".scss", ".css", ".json", ".po", ".md", ".txt"})
MAX_FILE_BYTES = 128 * 1024
MAX_FILES = 80
MAX_TOTAL_BYTES = 1024 * 1024
MAX_DEPTH = 6
MAX_PATH_CHARS = 160
MAX_LISTED = 500  # fichiers renvoyés au plus : le code du module peut en créer d'autres que l'apprenant ne voit pas

SEGMENT = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}")
MODULE_NAME = re.compile(r"[a-z][a-z0-9_]{2,40}")


class WorkspaceError(ValueError):
    """Chemin, contenu ou quota refusé. Le message est destiné à l'apprenant."""


class WorkspaceBusy(Exception):
    """Une application des modifications est déjà en cours sur ce lab."""


@dataclass(frozen=True)
class WorkspaceFile:
    path: str
    size: int


@dataclass
class ApplyOutcome:
    ok: bool
    seconds: float
    summary: str
    output: list[str]


@dataclass(frozen=True)
class Workspace:
    """Bloc `workspace:` de lab.yaml."""

    modules: tuple[str, ...]  # modules installés ou mis à jour à chaque « Appliquer »
    starter_dir: Path | None = None  # fichiers de départ copiés dans le conteneur au démarrage
    default_file: str | None = None  # fichier ouvert en premier dans l'éditeur


def validate_path(path: object, modules: Iterable[str] | None = None) -> str:
    """Renvoie le chemin s'il est sûr, sinon lève WorkspaceError (message pour l'apprenant)."""
    if not isinstance(path, str) or not path:
        raise WorkspaceError("Chemin de fichier manquant.")
    if len(path) > MAX_PATH_CHARS:
        raise WorkspaceError("Chemin trop long.")
    segments = path.split("/")
    if len(segments) < 2 or len(segments) > MAX_DEPTH:
        raise WorkspaceError(f"Le fichier doit être dans un dossier de module, sur {MAX_DEPTH} niveaux au plus.")
    for segment in segments:
        if not SEGMENT.fullmatch(segment) or ".." in segment or segment == "__pycache__":
            raise WorkspaceError(
                f"Nom refusé : « {segment[:40]} ». Utilisez des lettres, chiffres, « _ », « - » et « . » "
                "(pas de nom caché, pas de « .. »)."
            )
    if not MODULE_NAME.fullmatch(segments[0]):
        raise WorkspaceError(f"« {segments[0]} » n'est pas un nom de module valide (minuscules, chiffres, « _ »).")
    allowed = tuple(modules) if modules is not None else None
    if allowed is not None and segments[0] not in allowed:
        raise WorkspaceError("Le fichier doit être dans le module du lab : " + ", ".join(allowed) + ".")
    suffix = PurePosixPath(segments[-1]).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise WorkspaceError(
            f"Extension « {suffix or 'aucune'} » refusée. Autorisées : {', '.join(sorted(ALLOWED_EXTENSIONS))}."
        )
    return path


def encode_content(content: object) -> bytes:
    """Contenu texte → octets UTF-8, dans la limite de taille d'un fichier."""
    if not isinstance(content, str):
        raise WorkspaceError("Le contenu du fichier doit être du texte.")
    if "\x00" in content:
        raise WorkspaceError("Le fichier contient un caractère nul : ce n'est pas du texte.")
    try:
        data = content.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise WorkspaceError("Le fichier contient des caractères invalides.") from exc
    if len(data) > MAX_FILE_BYTES:
        raise WorkspaceError(f"Fichier trop volumineux (maximum {MAX_FILE_BYTES // 1024} Ko).")
    return data


def decode_content(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise WorkspaceError("Ce fichier n'est pas du texte UTF-8 : l'éditeur ne peut pas l'afficher.") from exc


def check_quota(existing: Mapping[str, int], path: str, size: int) -> None:
    """Refuse l'écriture qui dépasserait le nombre de fichiers ou le volume total autorisés."""
    after = {**existing, path: size}
    if len(after) > MAX_FILES:
        raise WorkspaceError(f"Trop de fichiers (maximum {MAX_FILES}). Supprimez-en avant d'en créer.")
    if sum(after.values()) > MAX_TOTAL_BYTES:
        raise WorkspaceError(f"Volume total dépassé (maximum {MAX_TOTAL_BYTES // 1024} Ko).")


def build_tar(files: Mapping[str, bytes], now: float | None = None) -> bytes:
    """Archive des fichiers (et de leurs dossiers) à extraire dans ROOT.

    La date de modification est réelle : avec une date ancienne et une taille identique, Python croit encore valide
    l'ancien fichier compilé (.pyc) et Odoo redémarrerait avec l'ancien code.
    """
    stamp = int(now if now is not None else time.time())
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        parents = {str(parent) for path in files for parent in PurePosixPath(path).parents}
        for directory in sorted(parents - {"."}):
            info = tarfile.TarInfo(directory)
            info.type, info.mode, info.mtime = tarfile.DIRTYPE, 0o755, stamp
            info.uid, info.gid = OWNER_UID, OWNER_GID
            archive.addfile(info)
        for path, data in sorted(files.items()):
            info = tarfile.TarInfo(path)
            info.size, info.mode, info.mtime = len(data), 0o644, stamp
            info.uid, info.gid = OWNER_UID, OWNER_GID
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def parse_workspace(raw: dict, lab_dir: Path) -> Workspace:
    """Lit et valide le bloc `workspace:` d'un lab (lève ValueError : le catalogue refuse le lab)."""
    modules = tuple(str(m) for m in raw.get("modules", []))
    if not 1 <= len(modules) <= 3 or not all(MODULE_NAME.fullmatch(m) for m in modules):
        raise ValueError("workspace.modules : 1 à 3 noms de modules techniques valides (minuscules et « _ »)")
    starter_dir = None
    if raw.get("starter"):
        starter_dir = (lab_dir / str(raw["starter"])).resolve()
        if not starter_dir.is_dir() or lab_dir.resolve() not in starter_dir.parents:
            raise ValueError("workspace.starter : dossier introuvable ou hors du dossier du lab")
        load_starter(starter_dir, modules)  # un fichier de départ invalide fait échouer le chargement du catalogue
    default_file = raw.get("ouvrir")
    if default_file is not None:
        try:
            validate_path(default_file, modules)
        except WorkspaceError as exc:
            raise ValueError(f"workspace.ouvrir : {exc}") from exc
    return Workspace(modules=modules, starter_dir=starter_dir, default_file=default_file)


def load_starter(directory: Path, modules: Iterable[str]) -> dict[str, bytes]:
    """Fichiers de départ d'un lab, relus du disque et validés comme ceux de l'apprenant."""
    modules = tuple(modules)
    files: dict[str, bytes] = {}
    for item in sorted(directory.rglob("*")):
        if item.is_dir():
            continue
        relative = item.relative_to(directory).as_posix()
        if item.is_symlink() or not item.is_file():
            raise ValueError(f"{relative} : seuls les fichiers ordinaires sont acceptés")
        try:
            validate_path(relative, modules)
            data = item.read_bytes()
            encode_content(decode_content(data))  # texte UTF-8, sans caractère nul, taille permise
            check_quota({k: len(v) for k, v in files.items()}, relative, len(data))
        except WorkspaceError as exc:
            raise ValueError(f"{relative} : {exc}") from exc
        files[relative] = data
    return files


# Une ligne de journal d'Odoo : « 2026-12-12 10:00:00,123 482 ERROR base odoo.modules.loading: message ».
_LOG_LINE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d+ \d+ (?P<level>[A-Z]+) ")
SUMMARY_LEVELS = frozenset({"WARNING", "ERROR", "CRITICAL"})


_FRAME = re.compile(r'^\s+File "(?P<file>[^"]+)", line \d+')


def _learner_frames_only(lines: list[str]) -> list[str]:
    """Dans une trace Python, garde les étapes situées dans le code de l'apprenant et retire celles d'Odoo."""
    kept: list[str] = []
    skipping = False
    for line in lines:
        frame = _FRAME.match(line)
        if frame:
            skipping = not frame["file"].startswith(ROOT)
        elif skipping and line.startswith("    "):  # code et repère « ^ » d'une étape retirée
            continue
        else:
            skipping = False
        if not skipping:
            kept.append(line)
    return kept


def summarize_output(raw: str, max_lines: int = 60, max_chars: int = 300) -> list[str]:
    """Garde ce qui aide l'apprenant : avertissements, erreurs et traces (les lignes d'information sont écartées).

    Dans une trace, seules les étapes du code de l'apprenant sont conservées : celles d'Odoo noient l'erreur.
    """
    kept: list[str] = []
    show = False
    for line in raw.splitlines():
        match = _LOG_LINE.match(line)
        if match:
            show = match["level"] in SUMMARY_LEVELS
        if show and line.strip():
            kept.append(line[:max_chars])
    kept = _learner_frames_only(kept)
    if len(kept) > max_lines:  # une trace très longue : on garde le début et la fin, là où est la cause
        kept = [*kept[:8], "… (lignes omises) …", *kept[-(max_lines - 9) :]]
    return kept


def has_fatal_error(raw: str) -> bool:
    """Odoo peut renvoyer le code 0 en journalisant une erreur critique : on la repère dans la sortie."""
    return any((m := _LOG_LINE.match(line)) and m["level"] == "CRITICAL" for line in raw.splitlines())
