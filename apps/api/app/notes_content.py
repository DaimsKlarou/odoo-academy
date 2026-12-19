"""Contenu en blocs du bloc-notes (document de l'éditeur, format JSON de ProseMirror / Tiptap).

- `validate` : liste blanche de blocs et de marques, tailles bornées, liens http(s)/mailto/relatifs seulement.
  Le navigateur n'affiche ce contenu qu'à travers le schéma de l'éditeur (jamais en HTML brut), mais l'API refuse
  tout de même ce qu'elle ne connaît pas.
- `extract_tasks` : cases à cocher (texte, échéance, rappel) pour la vue « Mes tâches » et les rappels.
- `to_markdown` : export Markdown (recherche, export, panneau de notes du lecteur de cours).
"""

import json
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

MAX_BYTES = 300_000
MAX_NODES = 8_000
MAX_DEPTH = 40

NODES = {
    "doc", "paragraph", "text", "heading", "bulletList", "orderedList", "listItem", "taskList", "taskItem",
    "blockquote", "codeBlock", "horizontalRule", "hardBreak", "table", "tableRow", "tableHeader", "tableCell",
    "callout", "chartBlock", "flowBlock", "dateChip",
}  # fmt: skip
MARKS = {"bold", "italic", "strike", "underline", "code", "highlight", "link"}
SAFE_HREF = re.compile(r"^(https?://|mailto:|/(?!/))", re.IGNORECASE)
TID = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
CALLOUT_TONES = {"info", "ok", "warn", "bad"}
# Bloc image des publications : uniquement une image envoyée sur la plateforme (app.images), jamais une adresse externe.
IMAGE_SRC = re.compile(r"^/backend/medias/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


class ContentError(ValueError):
    """Contenu refusé : message en français, renvoyé tel quel à l'utilisateur."""


def _scalar(value) -> bool:
    return value is None or isinstance(value, (str, int, float, bool))


def _check_attrs(node_type: str, attrs) -> None:
    if attrs is None:
        return
    if not isinstance(attrs, dict) or len(attrs) > 12:
        raise ContentError("Bloc mal formé")
    for key, value in attrs.items():
        if not isinstance(key, str) or len(key) > 32:
            raise ContentError("Bloc mal formé")
        if node_type == "chartBlock" and key == "rows":
            if not isinstance(value, list) or len(value) > 24:
                raise ContentError("Un graphique compte 24 valeurs au plus")
            for row in value:
                ok = isinstance(row, dict) and isinstance(row.get("label"), str) and len(row["label"]) <= 40
                number = row.get("value") if isinstance(row, dict) else None
                if not ok or not isinstance(number, (int, float)) or isinstance(number, bool):
                    raise ContentError("Valeur de graphique invalide")
        elif node_type == "flowBlock" and key == "steps":
            valid = isinstance(value, list) and len(value) <= 10
            if not valid or not all(isinstance(s, str) and len(s) <= 60 for s in value):
                raise ContentError("Un schéma compte 10 étapes de 60 caractères au plus")
        elif isinstance(value, list):
            if len(value) > 50 or not all(_scalar(v) for v in value):
                raise ContentError("Bloc mal formé")
        elif not _scalar(value) or (isinstance(value, str) and len(value) > 500):
            raise ContentError("Bloc mal formé")
    if node_type == "callout" and attrs.get("tone", "info") not in CALLOUT_TONES:
        raise ContentError("Encadré inconnu")
    if node_type == "dateChip" and attrs.get("date") is not None:
        parse_date(attrs["date"])


def parse_date(value) -> datetime:
    if not isinstance(value, str):
        raise ContentError("Date invalide")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ContentError("Date invalide") from exc
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def validate(doc, allow_images: bool = False) -> None:
    """Lève ContentError si le document n'est pas un document d'éditeur sain et de taille raisonnable.

    `allow_images` : les publications acceptent en plus le bloc « image » (pas le bloc-notes personnel).
    """
    if not isinstance(doc, dict) or doc.get("type") != "doc":
        raise ContentError("Contenu de note invalide")
    if len(json.dumps(doc, ensure_ascii=False)) > MAX_BYTES:
        raise ContentError("Note trop longue (300 Ko au plus) : découpez-la en sous-pages")
    count = 0
    stack = [(doc, 0)]
    while stack:
        node, depth = stack.pop()
        count += 1
        if count > MAX_NODES or depth > MAX_DEPTH:
            raise ContentError("Note trop complexe : découpez-la en sous-pages")
        if not isinstance(node, dict):
            raise ContentError("Bloc inconnu dans la note")
        if node.get("type") == "image" and allow_images:
            src = (node.get("attrs") or {}).get("src")
            if not isinstance(src, str) or not IMAGE_SRC.match(src):
                raise ContentError("Image refusée : envoyez-la depuis l'éditeur")
        elif node.get("type") not in NODES:
            raise ContentError("Bloc inconnu dans la note")
        _check_attrs(node["type"], node.get("attrs"))
        if node["type"] == "text" and (not isinstance(node.get("text"), str) or len(node["text"]) > 20_000):
            raise ContentError("Texte invalide")
        for mark in node.get("marks") or []:
            if not isinstance(mark, dict) or mark.get("type") not in MARKS:
                raise ContentError("Mise en forme inconnue")
            if mark["type"] == "link":
                href = (mark.get("attrs") or {}).get("href")
                if not isinstance(href, str) or not SAFE_HREF.match(href) or len(href) > 2000:
                    raise ContentError("Lien refusé : seules les adresses http(s), mailto et internes sont acceptées")
        children = node.get("content")
        if children is not None:
            if not isinstance(children, list):
                raise ContentError("Bloc mal formé")
            stack.extend((child, depth + 1) for child in children)


@dataclass
class Task:
    tid: str
    text: str
    done: bool
    due_at: datetime | None
    remind: bool


def _own_parts(item: dict):
    """Blocs propres d'un taskItem, sans ses sous-listes (une sous-tâche est une tâche à part)."""
    for child in item.get("content") or []:
        if child.get("type") not in ("taskList", "bulletList", "orderedList"):
            yield child


def _plain(node: dict) -> str:
    if node.get("type") == "text":
        return node.get("text", "")
    return " ".join(p for p in (_plain(c) for c in node.get("content") or []) if p)


def _first_chip(node: dict) -> dict | None:
    if node.get("type") == "dateChip":
        return node
    for child in node.get("content") or []:
        found = _first_chip(child)
        if found:
            return found
    return None


def extract_tasks(doc: dict) -> list[Task]:
    """Tâches du document. Donne un `tid` unique aux cases qui n'en ont pas (ou qui l'ont dupliqué par
    copier-coller) : le document est modifié en place, l'appelant enregistre ensuite cette version."""
    tasks: list[Task] = []
    seen: set[str] = set()
    stack = [doc]
    while stack:
        node = stack.pop()
        stack.extend(reversed(node.get("content") or []))
        if node.get("type") != "taskItem":
            continue
        attrs = node.setdefault("attrs", {})
        tid = attrs.get("tid")
        if not isinstance(tid, str) or not TID.match(tid) or tid in seen:
            tid = uuid.uuid4().hex[:16]
            attrs["tid"] = tid
        seen.add(tid)
        parts = list(_own_parts(node))
        text = " ".join(p for p in (_plain(part) for part in parts) if p).strip() or "(tâche sans titre)"
        chip = next((c for c in (_first_chip(part) for part in parts) if c), None)
        chip_attrs = (chip or {}).get("attrs") or {}
        due = parse_date(chip_attrs["date"]) if chip_attrs.get("date") else None
        remind = chip_attrs.get("remind", True) is not False
        tasks.append(Task(tid, text[:500], bool(attrs.get("checked")), due, remind))
    return tasks


def set_task_checked(doc: dict, tid: str, done: bool) -> bool:
    stack = [doc]
    while stack:
        node = stack.pop()
        if node.get("type") == "taskItem" and (node.get("attrs") or {}).get("tid") == tid:
            node["attrs"]["checked"] = done
            return True
        stack.extend(node.get("content") or [])
    return False


# ---------- Export Markdown ----------


def _date_label(value: str, tz: str) -> str:
    try:
        return parse_date(value).astimezone(ZoneInfo(tz)).strftime("%d/%m/%Y %H:%M")
    except (ContentError, KeyError, ValueError):
        return value


def _inline(nodes: list, tz: str) -> str:
    out = []
    for node in nodes or []:
        kind = node.get("type")
        if kind == "hardBreak":
            out.append("  \n")
        elif kind == "dateChip":
            out.append(f"📅 {_date_label((node.get('attrs') or {}).get('date', ''), tz)}")
        elif kind == "text":
            text = node.get("text", "")
            for mark in node.get("marks") or []:
                name = mark.get("type")
                if name == "bold":
                    text = f"**{text}**"
                elif name == "italic":
                    text = f"*{text}*"
                elif name == "code":
                    text = f"`{text}`"
                elif name == "strike":
                    text = f"~~{text}~~"
                elif name == "link":
                    text = f"[{text}]({(mark.get('attrs') or {}).get('href', '')})"
            out.append(text)
    return "".join(out)


def _cell_text(cell: dict, tz: str) -> str:
    return " ".join(_inline(part.get("content") or [], tz) for part in cell.get("content") or [])


def _block(node: dict, tz: str, indent: str = "") -> list[str]:
    kind = node.get("type")
    children = node.get("content") or []
    attrs = node.get("attrs") or {}
    if kind == "paragraph":
        return [indent + _inline(children, tz)]
    if kind == "heading":
        level = max(1, min(3, int(attrs.get("level") or 2)))
        return ["#" * level + " " + _inline(children, tz)]
    if kind in ("bulletList", "orderedList", "taskList"):
        lines: list[str] = []
        for i, item in enumerate(children, start=1):
            if kind == "orderedList":
                bullet = f"{i}. "
            elif kind == "taskList":
                bullet = "- [x] " if (item.get("attrs") or {}).get("checked") else "- [ ] "
            else:
                bullet = "- "
            sub = [line for part in item.get("content") or [] for line in _block(part, tz, indent + "  ")]
            if sub:
                sub[0] = indent + bullet + sub[0].lstrip()
            lines.extend(sub)
        return lines
    if kind in ("blockquote", "callout"):
        return ["> " + line for part in children for line in _block(part, tz)]
    if kind == "codeBlock":
        return ["```" + str(attrs.get("language") or ""), _plain(node), "```"]
    if kind == "horizontalRule":
        return ["---"]
    if kind == "table":
        rows = [[_cell_text(cell, tz) for cell in row.get("content") or []] for row in children]
        if not rows:
            return []
        lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0])]
        return lines + ["| " + " | ".join(r) + " |" for r in rows[1:]]
    if kind == "chartBlock":
        rows = attrs.get("rows") or []
        title = attrs.get("title") or "Graphique"
        return [f"**{title}**", ""] + [f"- {r.get('label', '')} : {r.get('value', '')}" for r in rows]
    if kind == "flowBlock":
        return [" → ".join(attrs.get("steps") or [])]
    if kind == "image":
        alt = str(attrs.get("alt") or "image").replace("]", "")
        return [f"![{alt}]({attrs.get('src', '')})"]
    return [_inline(children, tz)] if children else []


def to_markdown(doc: dict, tz: str = "Africa/Abidjan") -> str:
    blocks = ["\n".join(_block(node, tz)) for node in doc.get("content") or []]
    return "\n\n".join(b for b in blocks if b.strip())[:100_000]
