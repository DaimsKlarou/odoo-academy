"use client";

import { defaultKeymap, history, historyKeymap, indentWithTab, temporarilySetTabFocusMode } from "@codemirror/commands";
import { javascript } from "@codemirror/lang-javascript";
import { json } from "@codemirror/lang-json";
import { python } from "@codemirror/lang-python";
import { xml } from "@codemirror/lang-xml";
import { bracketMatching, HighlightStyle, indentOnInput, indentUnit, syntaxHighlighting } from "@codemirror/language";
import { EditorState, type Extension } from "@codemirror/state";
import { drawSelection, EditorView, highlightActiveLine, keymap, lineNumbers } from "@codemirror/view";
import { tags } from "@lezer/highlight";
import { useEffect, useRef } from "react";

/**
 * Éditeur de code de l'espace de code des labs (CodeMirror 6). Chargé à la demande par lab-workspace.tsx :
 * les autres pages n'embarquent rien de ce code.
 *
 * Les couleurs viennent des variables CSS de la charte (thème clair, sombre ou système sans rien de plus).
 * Les feuilles de style que CodeMirror crée à l'exécution portent le nonce de la CSP (balise csp-nonce du layout).
 */

const highlight = HighlightStyle.define([
  { tag: [tags.keyword, tags.operatorKeyword, tags.modifier, tags.controlKeyword], color: "var(--brand)", fontWeight: "600" },
  { tag: [tags.string, tags.special(tags.string), tags.regexp], color: "var(--teal)" },
  { tag: [tags.number, tags.bool, tags.null, tags.atom], color: "var(--accent)" },
  { tag: [tags.comment, tags.lineComment, tags.blockComment], color: "var(--muted)", fontStyle: "italic" },
  { tag: [tags.function(tags.variableName), tags.definition(tags.variableName), tags.className], color: "var(--ok)" },
  { tag: [tags.tagName, tags.angleBracket], color: "var(--brand)" },
  { tag: tags.attributeName, color: "var(--accent)" },
  { tag: tags.propertyName, color: "var(--teal)" },
]);

const theme = EditorView.theme({
  "&": { height: "100%", color: "var(--foreground)", backgroundColor: "var(--surface)", fontSize: "13px" },
  ".cm-scroller": { fontFamily: "var(--font-jetbrains), ui-monospace, monospace", lineHeight: "1.6", overflow: "auto" },
  ".cm-content": { caretColor: "var(--foreground)", padding: "8px 0" },
  ".cm-gutters": { backgroundColor: "var(--background)", color: "var(--muted)", border: "none" },
  ".cm-activeLine": { backgroundColor: "color-mix(in srgb, var(--brand) 8%, transparent)" },
  ".cm-activeLineGutter": { backgroundColor: "color-mix(in srgb, var(--brand) 14%, transparent)" },
  ".cm-cursor, .cm-dropCursor": { borderLeftColor: "var(--foreground)" },
  "&.cm-focused": { outline: "2px solid var(--brand)", outlineOffset: "-2px" },
  ".cm-selectionBackground, &.cm-focused > .cm-scroller > .cm-selectionLayer .cm-selectionBackground": {
    backgroundColor: "color-mix(in srgb, var(--brand) 28%, transparent)",
  },
  ".cm-matchingBracket": { backgroundColor: "color-mix(in srgb, var(--accent) 30%, transparent)", outline: "none" },
});

function languageFor(path: string): Extension {
  const extension = path.slice(path.lastIndexOf(".") + 1).toLowerCase();
  if (extension === "py") return python();
  if (extension === "xml") return xml();
  if (extension === "js") return javascript();
  if (extension === "json") return json();
  return [];
}

type Props = {
  path: string;
  /** Contenu au chargement du fichier : le composant n'est recréé (key) que pour un autre fichier. */
  initial: string;
  onChange: (value: string) => void;
  onSave: () => void;
};

export default function CodeEditor({ path, initial, onChange, onSave }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const handlers = useRef({ onChange, onSave });

  useEffect(() => {
    handlers.current = { onChange, onSave };
  });

  useEffect(() => {
    const parent = host.current;
    if (!parent) return;
    const nonce = document.querySelector<HTMLMetaElement>('meta[name="csp-nonce"]')?.content;
    const extensions: Extension[] = [
      lineNumbers(),
      history(),
      drawSelection(),
      highlightActiveLine(),
      indentOnInput(),
      bracketMatching(),
      syntaxHighlighting(highlight),
      theme,
      EditorState.tabSize.of(4),
      indentUnit.of("    "),
      languageFor(path),
      keymap.of([
        {
          key: "Mod-s",
          preventDefault: true,
          run: () => {
            handlers.current.onSave();
            return true;
          },
        },
        // Tab indente ; Échap puis Tab permet de quitter l'éditeur au clavier (accessibilité).
        { key: "Escape", run: temporarilySetTabFocusMode },
        indentWithTab,
        ...defaultKeymap,
        ...historyKeymap,
      ]),
      EditorView.updateListener.of((update) => {
        if (update.docChanged) handlers.current.onChange(update.state.doc.toString());
      }),
      EditorView.contentAttributes.of({ "aria-label": `Code de ${path}`, spellcheck: "false", autocapitalize: "off" }),
    ];
    if (nonce) extensions.push(EditorView.cspNonce.of(nonce));
    const view = new EditorView({ parent, state: EditorState.create({ doc: initial, extensions }) });
    return () => view.destroy();
  }, [path, initial]);

  return <div ref={host} className="absolute inset-0" />;
}
