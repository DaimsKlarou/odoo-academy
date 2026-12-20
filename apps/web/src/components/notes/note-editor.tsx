"use client";

/**
 * Éditeur en blocs du bloc-notes (Tiptap) : menu « / », barre de mise en forme sur la sélection, poignée de bloc
 * (glisser-déposer, monter / descendre, dupliquer, transformer, supprimer), raccourcis Alt+Maj+↑/↓.
 *
 * CSP : `injectCSS: false` (la feuille de base de ProseMirror est dans globals.css) ; les positions des menus
 * flottants passent par `style` React (CSSOM), autorisé par la politique sans style en ligne.
 */

import Highlight from "@tiptap/extension-highlight";
import { TaskList } from "@tiptap/extension-list";
import { Table, TableCell, TableHeader, TableRow } from "@tiptap/extension-table";
import { Placeholder } from "@tiptap/extensions";
import { NodeSelection, TextSelection } from "@tiptap/pm/state";
import { type Editor, EditorContent, Extension, type JSONContent, useEditor, useEditorState } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { CALLOUTS, Callout, ChartBlock, DateChip, FlowBlock, PlatformImage, TaskItemWithId, at, useDismiss } from "@/components/notes/blocks";

const SAFE_HREF = /^(https?:\/\/|mailto:|\/(?!\/))/i;

// ---------- Déplacement de blocs ----------

function moveBlock(editor: Editor, pos: number, dir: -1 | 1): boolean {
  const { state, view } = editor;
  const node = state.doc.nodeAt(pos);
  if (!node) return false;
  const index = state.doc.resolve(pos).index(0);
  const target = index + dir;
  if (target < 0 || target >= state.doc.childCount) return false;
  const other = state.doc.child(target);
  const tr = state.tr.delete(pos, pos + node.nodeSize);
  const insertAt = dir < 0 ? pos - other.nodeSize : pos + other.nodeSize;
  tr.insert(insertAt, node);
  const inside = Math.min(insertAt + 1, tr.doc.content.size);
  tr.setSelection(node.isTextblock || node.childCount ? TextSelection.near(tr.doc.resolve(inside)) : NodeSelection.create(tr.doc, insertAt));
  view.dispatch(tr.scrollIntoView());
  view.focus();
  return true;
}

const BlockKeys = Extension.create({
  name: "blockKeys",
  addKeyboardShortcuts() {
    const move = (dir: -1 | 1) => () => {
      const { selection } = this.editor.state;
      const pos = selection instanceof NodeSelection && selection.$from.depth === 0 ? selection.from : selection.$from.depth >= 1 ? selection.$from.before(1) : -1;
      return pos >= 0 && moveBlock(this.editor, pos, dir);
    };
    return { "Alt-Shift-ArrowUp": move(-1), "Alt-Shift-ArrowDown": move(1) };
  },
});

// ---------- Menu « / » ----------

type SlashItem = { id: string; label: string; hint: string; icon: string; keys: string; run: (editor: Editor) => void };

function insertBlock(editor: Editor, node: JSONContent) {
  const { $from } = editor.state.selection;
  const parent = $from.parent;
  if ($from.depth === 1 && parent.type.name === "paragraph" && parent.content.size === 0) {
    editor.chain().focus().insertContentAt({ from: $from.before(), to: $from.after() }, node).run();
  } else {
    editor.chain().focus().insertContent(node).run();
  }
}

function insertDate(editor: Editor) {
  editor
    .chain()
    .focus()
    .insertContent([
      { type: "dateChip", attrs: { date: at(1, 9), remind: true } },
      { type: "text", text: " " },
    ])
    .run();
}

const SLASH_ITEMS: SlashItem[] = [
  { id: "p", label: "Texte", hint: "Paragraphe simple", icon: "¶", keys: "texte paragraphe", run: (e) => e.chain().focus().setParagraph().run() },
  { id: "h1", label: "Titre 1", hint: "Grand titre de section", icon: "H1", keys: "titre heading h1", run: (e) => e.chain().focus().toggleHeading({ level: 1 }).run() },
  { id: "h2", label: "Titre 2", hint: "Titre moyen", icon: "H2", keys: "titre heading h2 sous", run: (e) => e.chain().focus().toggleHeading({ level: 2 }).run() },
  { id: "h3", label: "Titre 3", hint: "Petit titre", icon: "H3", keys: "titre heading h3", run: (e) => e.chain().focus().toggleHeading({ level: 3 }).run() },
  { id: "todo", label: "Liste de tâches", hint: "Cases à cocher", icon: "☑", keys: "tache todo case cocher checklist", run: (e) => e.chain().focus().toggleTaskList().run() },
  {
    id: "todo-date",
    label: "Tâche avec échéance",
    hint: "Case à cocher + date et rappel",
    icon: "⏰",
    keys: "tache echeance rappel date deadline",
    run: (e) => {
      if (!e.isActive("taskItem")) e.chain().focus().toggleTaskList().run();
      insertDate(e);
    },
  },
  { id: "date", label: "Date", hint: "Pastille de date (demain 9 h)", icon: "📅", keys: "date jour calendrier echeance", run: insertDate },
  { id: "ul", label: "Liste à puces", hint: "Liste simple", icon: "•", keys: "liste puces bullet", run: (e) => e.chain().focus().toggleBulletList().run() },
  { id: "ol", label: "Liste numérotée", hint: "Étapes 1, 2, 3", icon: "1.", keys: "liste numerotee ordonnee etapes", run: (e) => e.chain().focus().toggleOrderedList().run() },
  ...(Object.keys(CALLOUTS) as (keyof typeof CALLOUTS)[]).map((tone) => ({
    id: `callout-${tone}`,
    label: `Encadré ${CALLOUTS[tone].label.toLowerCase()}`,
    hint: "Bloc coloré qui ressort",
    icon: CALLOUTS[tone].icon,
    keys: "encadre callout note info alerte attention conseil erreur",
    run: (e: Editor) => e.chain().focus().wrapIn("callout", { tone }).run(),
  })),
  { id: "table", label: "Tableau", hint: "3 × 3 avec en-tête", icon: "▦", keys: "tableau table grille", run: (e) => e.chain().focus().insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run() },
  { id: "chart", label: "Graphique", hint: "Barres ou courbe", icon: "📊", keys: "graphique chart barres courbe stats", run: (e) => insertBlock(e, { type: "chartBlock" }) },
  { id: "flow", label: "Schéma de flux", hint: "Étapes reliées par des flèches", icon: "🔀", keys: "schema flux processus etapes fleches diagramme", run: (e) => insertBlock(e, { type: "flowBlock" }) },
  { id: "quote", label: "Citation", hint: "Texte mis en retrait", icon: "❝", keys: "citation quote", run: (e) => e.chain().focus().toggleBlockquote().run() },
  { id: "code", label: "Code", hint: "Bloc de code", icon: "</>", keys: "code python xml sql", run: (e) => e.chain().focus().toggleCodeBlock().run() },
  { id: "hr", label: "Séparateur", hint: "Ligne horizontale", icon: "—", keys: "separateur ligne divider", run: (e) => e.chain().focus().setHorizontalRule().run() },
];

function normalize(value: string): string {
  return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

type Slash = { from: number; to: number; query: string; left: number; top: number; bottom: number };

// ---------- Éditeur ----------

type Props = {
  initial: JSONContent;
  onChange?: (doc: JSONContent) => void;
  /** Place le curseur dans le texte à l'ouverture (nouvelle page). */
  autoFocus?: boolean;
  /** Lecture seule (affichage d'une publication) : ni barres, ni poignées, ni menu « / ». */
  readOnly?: boolean;
  /** Publications : ajoute le bloc « Image » ; renvoie l'image envoyée (ou null si annulé). */
  onImage?: () => Promise<{ src: string; alt: string } | null>;
  ariaLabel?: string;
  placeholder?: string;
  /** Zone courte (notes du lecteur de cours) au lieu d'une page entière. */
  compact?: boolean;
};

export function NoteEditor({
  initial,
  onChange,
  autoFocus = false,
  readOnly = false,
  onImage,
  ariaLabel = "Contenu de la page",
  placeholder,
  compact = false,
}: Props) {
  const height = compact ? "min-h-24 pb-2" : "min-h-[45vh] pb-32";
  const [slash, setSlash] = useState<Slash | null>(null);
  const [active, setActive] = useState(0);
  const dismissed = useRef<number | null>(null);
  const keyHandler = useRef<(event: KeyboardEvent) => boolean>(() => false);
  const changeRef = useRef(onChange);
  useEffect(() => {
    changeRef.current = onChange;
  }, [onChange]);
  const hasImages = Boolean(onImage);
  const slashItems = useMemo<SlashItem[]>(
    () =>
      onImage
        ? [
            ...SLASH_ITEMS,
            {
              id: "image",
              label: "Image",
              hint: "Photo ou capture d'écran (5 Mo)",
              icon: "🖼",
              keys: "image photo capture ecran illustration",
              run: (e) => void onImage().then((img) => img && insertBlock(e, { type: "image", attrs: img })),
            },
          ]
        : SLASH_ITEMS,
    [onImage],
  );

  const detect = useCallback((editor: Editor) => {
    const { selection } = editor.state;
    const { $from, empty } = selection;
    if (!empty || $from.parent.type.name === "codeBlock") {
      setSlash(null);
      return;
    }
    const before = $from.parent.textBetween(0, $from.parentOffset, undefined, "\ufffc");
    const match = /(?:^|\s)\/([\p{L}\p{N} ]{0,24})$/u.exec(before);
    if (!match || match[1].endsWith("  ")) {
      setSlash(null);
      dismissed.current = null;
      return;
    }
    const from = $from.pos - match[1].length - 1;
    if (dismissed.current === from) return;
    const coords = editor.view.coordsAtPos(from);
    setSlash((prev) => {
      if (!prev || prev.query !== match[1]) setActive(0);
      return { from, to: $from.pos, query: match[1], left: coords.left, top: coords.top, bottom: coords.bottom };
    });
  }, []);

  const editor = useEditor({
    immediatelyRender: false,
    injectCSS: false,
    autofocus: autoFocus ? "end" : false,
    editable: !readOnly,
    extensions: [
      StarterKit.configure({
        heading: { levels: [1, 2, 3] },
        link: {
          openOnClick: false,
          autolink: true,
          defaultProtocol: "https",
          isAllowedUri: (url, ctx) => ctx.defaultValidate(url) && SAFE_HREF.test(url),
        },
      }),
      TaskList,
      TaskItemWithId,
      Table.configure({ resizable: false }),
      TableRow,
      TableHeader,
      TableCell,
      Highlight,
      Placeholder.configure({
        showOnlyCurrent: true,
        placeholder: ({ node, pos, editor: ed }) => {
          if (node.type.name === "heading") return `Titre ${node.attrs.level}`;
          const parent = pos > 0 ? ed.state.doc.resolve(pos).parent.type.name : "doc";
          if (parent === "taskItem") return "À faire… (tapez « / » puis « date » pour une échéance)";
          if (parent === "tableCell" || parent === "tableHeader") return "";
          return placeholder ?? "Écrivez, ou tapez « / » pour insérer un bloc…";
        },
      }),
      Callout,
      ChartBlock,
      FlowBlock,
      DateChip,
      PlatformImage,
      BlockKeys,
    ],
    content: initial,
    editorProps: {
      attributes: readOnly
        ? { class: "note-doc", "aria-label": ariaLabel }
        : { class: `note-doc ${height}`, "aria-label": ariaLabel, spellcheck: "true" },
      handleKeyDown: (_view, event) => keyHandler.current(event),
    },
    onUpdate: ({ editor: ed }) => {
      changeRef.current?.(ed.getJSON());
      detect(ed);
    },
    onSelectionUpdate: ({ editor: ed }) => detect(ed),
    onBlur: () => setSlash(null),
  });

  const items = useMemo(() => {
    if (!slash) return [];
    // Début de mot : « graph » trouve « Graphique », pas « Texte » (mot-clé « paragraphe »).
    const tokens = normalize(slash.query.trim()).split(/\s+/).filter(Boolean);
    if (!tokens.length) return slashItems;
    const matches = slashItems.filter((it) => {
      const words = normalize(`${it.label} ${it.keys}`).split(/[\s-]+/);
      return tokens.every((t) => words.some((w) => w.startsWith(t)));
    });
    const inLabel = (it: SlashItem) => (normalize(it.label).startsWith(tokens[0]) ? 0 : 1);
    return matches.sort((a, b) => inLabel(a) - inLabel(b));
  }, [slash, slashItems]);

  const pick = useCallback(
    (item: SlashItem) => {
      if (!editor || !slash) return;
      editor.chain().focus().deleteRange({ from: slash.from, to: slash.to }).run();
      setSlash(null);
      item.run(editor);
    },
    [editor, slash],
  );

  useEffect(() => {
    keyHandler.current = (event: KeyboardEvent) => {
      if (!slash) return false;
      if (event.key === "Escape") {
        dismissed.current = slash.from;
        setSlash(null);
        return true;
      }
      if (!items.length) return false;
      if (event.key === "ArrowDown") {
        setActive((a) => (a + 1) % items.length);
        return true;
      }
      if (event.key === "ArrowUp") {
        setActive((a) => (a - 1 + items.length) % items.length);
        return true;
      }
      if (event.key === "Enter" || event.key === "Tab") {
        pick(items[Math.min(active, items.length - 1)]);
        return true;
      }
      return false;
    };
  }, [slash, items, active, pick]);

  if (!editor) return <div className={readOnly ? "min-h-24" : height} aria-busy="true" />;
  if (readOnly) return <EditorContent editor={editor} />;
  return (
    <div className="relative">
      <QuickBar editor={editor} onImage={hasImages ? () => slashItems[slashItems.length - 1].run(editor) : undefined} />
      <BlockGutter editor={editor}>
        <EditorContent editor={editor} />
      </BlockGutter>
      <SelectionBar editor={editor} />
      {slash && items.length > 0 && <SlashMenu slash={slash} items={items} active={active} onPick={pick} onHover={setActive} />}
    </div>
  );
}

// ---------- Menu « / » (rendu) ----------

function SlashMenu({ slash, items, active, onPick, onHover }: { slash: Slash; items: SlashItem[]; active: number; onPick: (it: SlashItem) => void; onHover: (i: number) => void }) {
  const listRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    listRef.current?.querySelector(`[data-index="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [active]);
  const height = 320;
  const below = typeof window === "undefined" || slash.bottom + height + 12 < window.innerHeight;
  const left = typeof window === "undefined" ? slash.left : Math.min(slash.left, window.innerWidth - 300);
  // Portail : un parent animé (transform) ferait de `fixed` une position relative à lui, pas à l'écran.
  return createPortal(
    <div
      ref={listRef}
      role="listbox"
      aria-label="Insérer un bloc"
      className="panel fixed z-50 max-h-80 w-72 overflow-y-auto p-1.5 shadow-2xl"
      style={below ? { left, top: slash.bottom + 6 } : { left, bottom: window.innerHeight - slash.top + 6 }}
    >
      <p className="label px-2 pt-1 pb-1.5">Blocs</p>
      {items.map((item, i) => (
        <button
          key={item.id}
          type="button"
          role="option"
          aria-selected={i === active}
          data-index={i}
          onMouseDown={(e) => {
            e.preventDefault();
            onPick(item);
          }}
          onMouseEnter={() => onHover(i)}
          className={`flex w-full items-center gap-3 rounded-xl px-2 py-1.5 text-left ${i === active ? "bg-brand/10" : ""}`}
        >
          <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-border bg-background text-sm font-bold text-brand">{item.icon}</span>
          <span className="min-w-0">
            <span className="block text-sm font-semibold">{item.label}</span>
            <span className="block truncate text-xs text-muted">{item.hint}</span>
          </span>
        </button>
      ))}
    </div>,
    document.body,
  );
}

// ---------- Barre d'insertion rapide (visible, utile au tactile) ----------

function QuickBar({ editor, onImage }: { editor: Editor; onImage?: () => void }) {
  const run = (fn: () => void) => (e: React.MouseEvent) => {
    e.preventDefault();
    fn();
  };
  const btn = "inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs font-medium text-muted transition hover:bg-brand/10 hover:text-brand";
  return (
    <div className="sticky top-14 z-20 -mx-1 mb-3 flex flex-wrap items-center gap-0.5 rounded-xl border border-border bg-background/90 p-1 backdrop-blur" aria-label="Insérer">
      <button type="button" className={btn} onMouseDown={run(() => editor.chain().focus().insertContent("/").run())}>
        <span aria-hidden className="font-bold">＋</span> Bloc
      </button>
      <button type="button" className={btn} onMouseDown={run(() => editor.chain().focus().toggleTaskList().run())}>
        <span aria-hidden>☑</span> Tâche
      </button>
      <button type="button" className={btn} onMouseDown={run(() => insertDate(editor))}>
        <span aria-hidden>📅</span> Échéance
      </button>
      <button type="button" className={btn} onMouseDown={run(() => editor.chain().focus().toggleHeading({ level: 2 }).run())}>
        <span aria-hidden className="font-bold">H</span> Titre
      </button>
      <button type="button" className={btn} onMouseDown={run(() => insertBlock(editor, { type: "chartBlock" }))}>
        <span aria-hidden>📊</span> Graphique
      </button>
      <button type="button" className={btn} onMouseDown={run(() => insertBlock(editor, { type: "flowBlock" }))}>
        <span aria-hidden>🔀</span> Schéma
      </button>
      {onImage && (
        <button type="button" className={btn} onMouseDown={run(onImage)}>
          <span aria-hidden>🖼</span> Image
        </button>
      )}
      <span className="flex-1" />
      <button type="button" className={btn} aria-label="Annuler" title="Annuler (Ctrl+Z)" onMouseDown={run(() => editor.chain().focus().undo().run())}>
        ↶
      </button>
      <button type="button" className={btn} aria-label="Rétablir" title="Rétablir (Ctrl+Maj+Z)" onMouseDown={run(() => editor.chain().focus().redo().run())}>
        ↷
      </button>
    </div>
  );
}

// ---------- Barre de mise en forme sur la sélection ----------

type Box = { left: number; top: number };

function placeAbove(editor: Editor, pos: number): Box {
  const start = editor.view.coordsAtPos(pos);
  return { left: Math.max(8, Math.min(start.left, window.innerWidth - 380)), top: Math.max(8, start.top - 48) };
}

function SelectionBar({ editor }: { editor: Editor }) {
  // Pendant la saisie d'un lien, la barre reste où elle était (le champ prend le focus, l'éditeur le perd).
  const [linkBox, setLinkBox] = useState<Box | null>(null);
  const [href, setHref] = useState("");
  const linking = linkBox !== null;
  const ui = useEditorState({
    editor,
    selector: ({ editor: ed }) => {
      const sel = ed.state.selection;
      return {
        show: !sel.empty && !(sel instanceof NodeSelection) && ed.isFocused,
        from: sel.from,
        to: sel.to,
        bold: ed.isActive("bold"),
        italic: ed.isActive("italic"),
        underline: ed.isActive("underline"),
        strike: ed.isActive("strike"),
        code: ed.isActive("code"),
        highlight: ed.isActive("highlight"),
        link: ed.isActive("link"),
        linkHref: (ed.getAttributes("link").href as string | undefined) ?? "",
      };
    },
  });
  if (!ui.show && !linkBox) return null;
  const box = linkBox ?? placeAbove(editor, ui.from);

  const mark = (name: string, label: string, on: boolean, action: () => void, content: React.ReactNode) => (
    <button
      key={name}
      type="button"
      aria-label={label}
      aria-pressed={on}
      title={label}
      onMouseDown={(e) => {
        e.preventDefault();
        action();
      }}
      className={`grid h-8 min-w-8 place-items-center rounded-lg px-1.5 text-sm transition ${on ? "bg-brand text-white dark:text-background" : "hover:bg-brand/10"}`}
    >
      {content}
    </button>
  );
  function applyLink() {
    let value = href.trim();
    if (value && !/^[a-z]+:|^\//i.test(value)) value = `https://${value}`;
    const chain = editor.chain().focus().extendMarkRange("link");
    if (!value) chain.unsetLink().run();
    else if (SAFE_HREF.test(value)) chain.setLink({ href: value }).run();
    setLinkBox(null);
  }
  return createPortal(
    <div className="panel fixed z-50 flex items-center gap-0.5 p-1 shadow-xl" style={{ left: box.left, top: box.top }} role="toolbar" aria-label="Mise en forme">
      {linking ? (
        <form
          className="flex items-center gap-1"
          onSubmit={(e) => {
            e.preventDefault();
            applyLink();
          }}
        >
          <input
            autoFocus
            className="field mt-0 w-60 py-1 text-sm"
            placeholder="https://… (vide pour retirer)"
            value={href}
            onChange={(e) => setHref(e.target.value)}
            onKeyDown={(e) => e.key === "Escape" && setLinkBox(null)}
          />
          <button type="submit" className="btn-primary px-2.5 py-1 text-xs">
            OK
          </button>
        </form>
      ) : (
        <>
          {mark("b", "Gras", ui.bold, () => editor.chain().focus().toggleBold().run(), <b>B</b>)}
          {mark("i", "Italique", ui.italic, () => editor.chain().focus().toggleItalic().run(), <i className="font-serif">I</i>)}
          {mark("u", "Souligné", ui.underline, () => editor.chain().focus().toggleUnderline().run(), <span className="underline">U</span>)}
          {mark("s", "Barré", ui.strike, () => editor.chain().focus().toggleStrike().run(), <span className="line-through">S</span>)}
          {mark("hl", "Surligner", ui.highlight, () => editor.chain().focus().toggleHighlight().run(), <span className="rounded bg-accent/50 px-1">A</span>)}
          {mark("c", "Code", ui.code, () => editor.chain().focus().toggleCode().run(), <span className="font-mono text-xs">{"</>"}</span>)}
          {mark("a", "Lien", ui.link, () => {
            setHref(ui.linkHref);
            setLinkBox(box);
          }, <span aria-hidden>🔗</span>)}
        </>
      )}
    </div>,
    document.body,
  );
}

// ---------- Poignée de bloc ----------

/** Glisser un bloc entier : sélection du nœud, puis ProseMirror gère le dépôt (et l'indicateur de dépôt). */
function startDrag(editor: Editor, pos: number, e: React.DragEvent) {
  const view = editor.view;
  const sel = NodeSelection.create(view.state.doc, pos);
  view.dispatch(view.state.tr.setSelection(sel));
  const dom = view.nodeDOM(pos);
  e.dataTransfer.effectAllowed = "move";
  e.dataTransfer.setData("text/plain", sel.node.textContent);
  if (dom instanceof HTMLElement) e.dataTransfer.setDragImage(dom, 0, 0);
  view.dragging = { slice: sel.content(), move: true };
}

function BlockGutter({ editor, children }: { editor: Editor; children: React.ReactNode }) {
  const wrap = useRef<HTMLDivElement>(null);
  const [handle, setHandle] = useState<{ pos: number; top: number } | null>(null);
  const [menu, setMenu] = useState(false);
  const closeMenu = useCallback(() => setMenu(false), []);
  const menuRef = useDismiss(menu, closeMenu);

  function onMove(e: React.MouseEvent) {
    if (menu || !wrap.current) return;
    const view = editor.view;
    const rect = view.dom.getBoundingClientRect();
    const found = view.posAtCoords({ left: rect.left + 24, top: e.clientY });
    if (!found) return;
    const { doc } = view.state;
    const $p = doc.resolve(found.pos);
    let pos: number;
    if ($p.depth >= 1) pos = $p.before(1);
    else if (found.inside >= 0) {
      const $i = doc.resolve(found.inside);
      pos = $i.depth >= 1 ? $i.before(1) : found.inside;
    } else return;
    const dom = view.nodeDOM(pos);
    if (!(dom instanceof HTMLElement)) return;
    const top = dom.getBoundingClientRect().top - wrap.current.getBoundingClientRect().top;
    setHandle((h) => (h && h.pos === pos && h.top === top ? h : { pos, top }));
  }

  function nodeAt() {
    return handle ? editor.state.doc.nodeAt(handle.pos) : null;
  }

  function onDragStart(e: React.DragEvent) {
    if (!handle) return;
    startDrag(editor, handle.pos, e);
    setMenu(false);
  }

  function focusInside(pos: number) {
    const node = editor.state.doc.nodeAt(pos);
    if (node?.isTextblock || (node && !node.isAtom && node.childCount)) editor.chain().focus().setTextSelection(pos + 1).run();
    else editor.chain().focus().setNodeSelection(pos).run();
  }

  function act(action: "up" | "down" | "dup" | "del" | "p" | "h2" | "todo" | "add") {
    if (!handle) return;
    const node = nodeAt();
    if (!node) return;
    const { pos } = handle;
    setMenu(false);
    if (action === "up" || action === "down") moveBlock(editor, pos, action === "up" ? -1 : 1);
    else if (action === "dup") editor.chain().focus().insertContentAt(pos + node.nodeSize, node.toJSON()).run();
    else if (action === "del") editor.chain().focus().deleteRange({ from: pos, to: pos + node.nodeSize }).run();
    else if (action === "add") {
      editor.chain().focus().insertContentAt(pos + node.nodeSize, { type: "paragraph" }).setTextSelection(pos + node.nodeSize + 1).insertContent("/").run();
    } else {
      focusInside(pos);
      if (action === "p") editor.chain().focus().setParagraph().run();
      if (action === "h2") editor.chain().focus().setHeading({ level: 2 }).run();
      if (action === "todo") editor.chain().focus().toggleTaskList().run();
    }
    setHandle(null);
  }

  const node = nodeAt();
  const textual = Boolean(node && !node.isAtom);
  const item = "flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-sm hover:bg-brand/10";
  return (
    <div ref={wrap} className="relative pl-0 md:pl-12" onMouseMove={onMove} onMouseLeave={() => !menu && setHandle(null)}>
      {handle && (
        <div className="absolute left-0 z-30 hidden items-center md:flex" style={{ top: handle.top }} ref={menuRef as React.RefObject<HTMLDivElement>}>
          <button
            type="button"
            className="grid h-6 w-5 place-items-center rounded text-muted/70 hover:bg-brand/10 hover:text-brand"
            aria-label="Ajouter un bloc en dessous"
            title="Ajouter un bloc en dessous"
            onClick={() => act("add")}
          >
            ＋
          </button>
          <button
            type="button"
            draggable
            onDragStart={onDragStart}
            onDragEnd={() => setHandle(null)}
            onClick={() => setMenu((v) => !v)}
            className="grid h-6 w-5 cursor-grab place-items-center rounded text-muted/70 hover:bg-brand/10 hover:text-brand active:cursor-grabbing"
            aria-label="Déplacer le bloc ou ouvrir ses actions"
            title="Glisser pour déplacer · cliquer pour les actions"
            aria-expanded={menu}
          >
            ⋮⋮
          </button>
          {menu && (
            <div className="panel absolute top-7 left-0 z-50 w-56 p-1.5 shadow-xl" role="menu">
              <button type="button" role="menuitem" className={item} onClick={() => act("up")}>
                ↑ Monter <span className="ml-auto text-xs text-muted">Alt+Maj+↑</span>
              </button>
              <button type="button" role="menuitem" className={item} onClick={() => act("down")}>
                ↓ Descendre <span className="ml-auto text-xs text-muted">Alt+Maj+↓</span>
              </button>
              <button type="button" role="menuitem" className={item} onClick={() => act("dup")}>
                ⧉ Dupliquer
              </button>
              {textual && (
                <>
                  <p className="label px-2.5 pt-2 pb-1">Transformer en</p>
                  <button type="button" role="menuitem" className={item} onClick={() => act("p")}>
                    ¶ Texte
                  </button>
                  <button type="button" role="menuitem" className={item} onClick={() => act("h2")}>
                    H Titre
                  </button>
                  <button type="button" role="menuitem" className={item} onClick={() => act("todo")}>
                    ☑ Liste de tâches
                  </button>
                </>
              )}
              <div className="my-1 border-t border-border" />
              <button type="button" role="menuitem" className={`${item} text-bad hover:bg-bad/10`} onClick={() => act("del")}>
                🗑 Supprimer
              </button>
            </div>
          )}
        </div>
      )}
      {children}
    </div>
  );
}
