/**
 * Conversion Markdown → document de l'éditeur (JSON Tiptap / ProseMirror).
 *
 * Sert à ouvrir les anciennes notes (et celles prises dans le lecteur de cours) dans l'éditeur en blocs :
 * titres, listes, cases à cocher, citations, code, séparateurs, tableaux, gras / italique / code / liens.
 * L'export Markdown, lui, est produit par l'API (app/notes_content.py).
 */

export type JSONNode = {
  type: string;
  attrs?: Record<string, unknown>;
  content?: JSONNode[];
  marks?: { type: string; attrs?: Record<string, unknown> }[];
  text?: string;
};

const SAFE_HREF = /^(https?:\/\/|mailto:|\/(?!\/))/i;
const INLINE = /(\*\*([^*]+)\*\*|`([^`]+)`|\[([^\]]+)\]\(([^)\s]+)\)|\*([^*\s][^*]*)\*|_([^_\s][^_]*)_)/;

function text(value: string, marks?: JSONNode["marks"]): JSONNode {
  return marks && marks.length ? { type: "text", text: value, marks } : { type: "text", text: value };
}

/** Texte d'une ligne avec gras, italique, code et liens (liens http(s), mailto ou internes seulement). */
export function inline(source: string): JSONNode[] {
  const out: JSONNode[] = [];
  let rest = source;
  while (rest) {
    const match = INLINE.exec(rest);
    if (!match) {
      out.push(text(rest));
      break;
    }
    if (match.index > 0) out.push(text(rest.slice(0, match.index)));
    const [whole, , bold, code, label, href, italic, italic2] = match;
    if (bold) out.push(text(bold, [{ type: "bold" }]));
    else if (code) out.push(text(code, [{ type: "code" }]));
    else if (label && href && SAFE_HREF.test(href)) out.push(text(label, [{ type: "link", attrs: { href } }]));
    else if (label) out.push(text(label));
    else out.push(text(italic ?? italic2 ?? whole, [{ type: "italic" }]));
    rest = rest.slice(match.index + whole.length);
  }
  return out.filter((n) => n.text);
}

function paragraph(source: string): JSONNode {
  const content = inline(source.trim());
  return content.length ? { type: "paragraph", content } : { type: "paragraph" };
}

const BULLET = /^(\s*)[-*+]\s+(.*)$/;
const ORDERED = /^(\s*)\d+[.)]\s+(.*)$/;
const TASK = /^\[( |x|X)\]\s*(.*)$/;

type Item = { indent: number; ordered: boolean; task: boolean; checked: boolean; text: string };

function listItem(line: string): Item | null {
  const bullet = BULLET.exec(line);
  const ordered = bullet ? null : ORDERED.exec(line);
  const match = bullet ?? ordered;
  if (!match) return null;
  const task = bullet ? TASK.exec(match[2]) : null;
  return {
    indent: match[1].replace(/\t/g, "  ").length,
    ordered: Boolean(ordered),
    task: Boolean(task),
    checked: task ? task[1].toLowerCase() === "x" : false,
    text: task ? task[2] : match[2],
  };
}

/** Listes (imbriquées par indentation) : une suite de cases à cocher devient une liste de tâches. */
function buildList(items: Item[], start: number, indent: number): [JSONNode, number] {
  const first = items[start];
  const type = first.task ? "taskList" : first.ordered ? "orderedList" : "bulletList";
  const children: JSONNode[] = [];
  let i = start;
  while (i < items.length && items[i].indent >= indent) {
    const item = items[i];
    if (item.indent > indent) {
      const [sub, next] = buildList(items, i, item.indent);
      const last = children[children.length - 1];
      if (last) last.content = [...(last.content ?? []), sub];
      i = next;
      continue;
    }
    if (item.task !== first.task || (!item.task && item.ordered !== first.ordered)) break;
    const node: JSONNode = item.task
      ? { type: "taskItem", attrs: { checked: item.checked }, content: [paragraph(item.text)] }
      : { type: "listItem", content: [paragraph(item.text)] };
    children.push(node);
    i += 1;
  }
  return [{ type, content: children }, i];
}

function cells(line: string): string[] {
  return line
    .trim()
    .replace(/^\||\|$/g, "")
    .split("|")
    .map((c) => c.trim());
}

function table(rows: string[][]): JSONNode {
  const width = Math.max(...rows.map((r) => r.length));
  return {
    type: "table",
    content: rows.map((row, r) => ({
      type: "tableRow",
      content: Array.from({ length: width }, (_, c) => ({
        type: r === 0 ? "tableHeader" : "tableCell",
        content: [paragraph(row[c] ?? "")],
      })),
    })),
  };
}

const TABLE_RULE = /^\s*\|?[\s:|-]+\|?\s*$/;
const BLOCK_START = /^(#{1,3}\s|```|>|\||(-{3,})$)/;

export function markdownToDoc(source: string): JSONNode {
  const lines = source.replace(/\r\n?/g, "\n").split("\n");
  const blocks: JSONNode[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();
    if (!trimmed) {
      i += 1;
      continue;
    }
    const fence = /^```(\w*)/.exec(trimmed);
    if (fence) {
      const code: string[] = [];
      i += 1;
      while (i < lines.length && !lines[i].trim().startsWith("```")) code.push(lines[i++]);
      i += 1;
      const value = code.join("\n");
      blocks.push({ type: "codeBlock", attrs: { language: fence[1] || null }, ...(value ? { content: [text(value)] } : {}) });
      continue;
    }
    const heading = /^(#{1,3})\s+(.*)$/.exec(trimmed);
    if (heading) {
      blocks.push({ type: "heading", attrs: { level: heading[1].length }, content: inline(heading[2]) });
      i += 1;
      continue;
    }
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
      blocks.push({ type: "horizontalRule" });
      i += 1;
      continue;
    }
    if (trimmed.startsWith(">")) {
      const quote: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith(">")) quote.push(lines[i++].trim().replace(/^>\s?/, ""));
      blocks.push({ type: "blockquote", content: markdownToDoc(quote.join("\n")).content ?? [paragraph("")] });
      continue;
    }
    if (trimmed.startsWith("|") && i + 1 < lines.length && TABLE_RULE.test(lines[i + 1]) && lines[i + 1].includes("-")) {
      const rows = [cells(line)];
      i += 2;
      while (i < lines.length && lines[i].trim().startsWith("|")) rows.push(cells(lines[i++]));
      blocks.push(table(rows));
      continue;
    }
    if (listItem(line)) {
      const items: Item[] = [];
      while (i < lines.length && lines[i].trim()) {
        const item = listItem(lines[i]);
        if (item) items.push(item);
        else if (items.length) items[items.length - 1].text += ` ${lines[i].trim()}`;
        i += 1;
      }
      const base = Math.min(...items.map((it) => it.indent));
      let k = 0;
      while (k < items.length) {
        const [list, next] = buildList(items, k, base);
        blocks.push(list);
        k = next > k ? next : k + 1;
      }
      continue;
    }
    const para: string[] = [];
    while (i < lines.length && lines[i].trim() && !BLOCK_START.test(lines[i].trim()) && !listItem(lines[i])) {
      para.push(lines[i++].trim());
    }
    if (!para.length) {
      blocks.push(paragraph(lines[i++]));
      continue;
    }
    const content: JSONNode[] = [];
    para.forEach((p, n) => {
      if (n > 0) content.push({ type: "hardBreak" });
      content.push(...inline(p));
    });
    blocks.push(content.length ? { type: "paragraph", content } : { type: "paragraph" });
  }
  return { type: "doc", content: blocks.length ? blocks : [{ type: "paragraph" }] };
}
