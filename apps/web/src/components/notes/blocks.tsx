"use client";

/**
 * Blocs propres au bloc-notes (éditeur Tiptap) : encadré coloré, graphique, schéma de flux, pastille de date
 * (échéance d'une tâche) et case à cocher à identifiant stable. Rendu 100 % React / SVG, sans HTML injecté ;
 * les attributs sont vérifiés côté serveur par app/notes_content.py (liste blanche).
 */

import { Node, mergeAttributes } from "@tiptap/core";
import { TaskItem } from "@tiptap/extension-list";
import { Plugin, PluginKey, type Transaction } from "@tiptap/pm/state";
import { NodeViewContent, NodeViewWrapper, ReactNodeViewRenderer, type ReactNodeViewProps } from "@tiptap/react";
import { useEffect, useRef, useState } from "react";

// ---------- Dates ----------

const DAY = 86_400_000;

function startOfDay(d: Date): number {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
}

/** « Aujourd'hui 14:00 », « Demain 09:00 », « lundi 09:00 », « 12 janv. 09:00 ». */
export function dueLabel(iso: string | null | undefined, now = new Date()): string {
  if (!iso) return "Sans date";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "Date invalide";
  const time = date.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
  const days = Math.round((startOfDay(date) - startOfDay(now)) / DAY);
  if (days === 0) return `Aujourd'hui ${time}`;
  if (days === 1) return `Demain ${time}`;
  if (days === -1) return `Hier ${time}`;
  if (days > 1 && days < 7) return `${date.toLocaleDateString("fr-FR", { weekday: "long" })} ${time}`;
  const sameYear = date.getFullYear() === now.getFullYear();
  const day = date.toLocaleDateString("fr-FR", { day: "numeric", month: "short", ...(sameYear ? {} : { year: "numeric" }) });
  return `${day} ${time}`;
}

export type DueState = "retard" | "aujourdhui" | "avenir" | "aucune";

export function dueState(iso: string | null | undefined, now = new Date()): DueState {
  if (!iso) return "aucune";
  const date = new Date(iso);
  if (date.getTime() < now.getTime()) return "retard";
  return startOfDay(date) === startOfDay(now) ? "aujourdhui" : "avenir";
}

/** Valeur d'un champ datetime-local (heure locale) ↔ ISO. */
function toLocalInput(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function at(daysFromToday: number, hour: number): string {
  const d = new Date();
  d.setDate(d.getDate() + daysFromToday);
  d.setHours(hour, 0, 0, 0);
  return d.toISOString();
}

function nextMonday(hour: number): string {
  const d = new Date();
  const delta = ((8 - d.getDay()) % 7) || 7;
  return at(delta, hour);
}

const QUICK = [
  { label: "Aujourd'hui 18:00", value: () => at(0, 18) },
  { label: "Demain 09:00", value: () => at(1, 9) },
  { label: "Lundi 09:00", value: () => nextMonday(9) },
  { label: "Dans une semaine", value: () => at(7, 9) },
];

const DUE_TONE: Record<DueState, string> = {
  retard: "border-bad/40 bg-bad/10 text-bad",
  aujourdhui: "border-accent/50 bg-accent/15 text-foreground",
  avenir: "border-teal/40 bg-teal/10 text-teal",
  aucune: "border-border bg-background text-muted",
};

/** Ferme un menu flottant au clic extérieur ou sur Échap. */
export function useDismiss(open: boolean, close: () => void) {
  const ref = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as globalThis.Node)) close();
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") close();
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open, close]);
  return ref;
}

function DateChipView({ node, updateAttributes, deleteNode, editor }: ReactNodeViewProps) {
  const date = (node.attrs.date as string | null) ?? null;
  const remind = node.attrs.remind !== false;
  const [open, setOpen] = useState(false);
  const ref = useDismiss(open, () => setOpen(false));
  const state = dueState(date);
  return (
    <NodeViewWrapper as="span" className="relative inline-block align-baseline" ref={ref}>
      <button
        type="button"
        contentEditable={false}
        onClick={() => editor.isEditable && setOpen((v) => !v)}
        className={`mx-0.5 inline-flex items-center gap-1 rounded-full border px-2 py-0 text-[0.82em] font-semibold whitespace-nowrap transition hover:brightness-95 ${DUE_TONE[state]}`}
        title={remind ? "Échéance avec rappel (cloche et e-mail)" : "Échéance sans rappel"}
      >
        <span aria-hidden>{remind ? "⏰" : "📅"}</span>
        {dueLabel(date)}
      </button>
      {open && (
        <span
          contentEditable={false}
          className="panel absolute top-full left-0 z-40 mt-1.5 block w-72 p-3 text-sm whitespace-normal shadow-xl"
        >
          <span className="label block">Échéance</span>
          <input
            type="datetime-local"
            className="field mt-1.5 text-sm"
            value={toLocalInput(date)}
            onChange={(e) => e.target.value && updateAttributes({ date: new Date(e.target.value).toISOString() })}
          />
          <span className="mt-2 flex flex-wrap gap-1.5">
            {QUICK.map((q) => (
              <button
                key={q.label}
                type="button"
                className="rounded-full border border-border px-2.5 py-0.5 text-xs hover:border-brand hover:text-brand"
                onClick={() => updateAttributes({ date: q.value() })}
              >
                {q.label}
              </button>
            ))}
          </span>
          <label className="mt-3 flex items-center gap-2 text-sm">
            <input type="checkbox" className="accent-brand" checked={remind} onChange={(e) => updateAttributes({ remind: e.target.checked })} />
            Me rappeler à l&apos;échéance (cloche + e-mail)
          </label>
          <span className="mt-3 flex justify-between">
            <button type="button" className="text-xs text-bad hover:underline" onClick={() => deleteNode()}>
              Retirer la date
            </button>
            <button type="button" className="btn-primary px-3 py-1 text-xs" onClick={() => setOpen(false)}>
              OK
            </button>
          </span>
        </span>
      )}
    </NodeViewWrapper>
  );
}

export const DateChip = Node.create({
  name: "dateChip",
  group: "inline",
  inline: true,
  atom: true,
  selectable: true,
  addAttributes() {
    return {
      date: { default: null, parseHTML: (el) => el.getAttribute("data-date"), renderHTML: (a) => ({ "data-date": a.date }) },
      remind: {
        default: true,
        parseHTML: (el) => el.getAttribute("data-remind") !== "false",
        renderHTML: (a) => ({ "data-remind": String(a.remind) }),
      },
    };
  },
  parseHTML() {
    return [{ tag: 'span[data-type="date"]' }];
  },
  renderHTML({ HTMLAttributes }) {
    return ["span", mergeAttributes(HTMLAttributes, { "data-type": "date" })];
  },
  renderText({ node }) {
    return `📅 ${dueLabel(node.attrs.date as string | null)}`;
  },
  addNodeView() {
    return ReactNodeViewRenderer(DateChipView);
  },
});

// ---------- Cases à cocher à identifiant stable ----------

function newId(): string {
  const c = globalThis.crypto;
  if (c && "randomUUID" in c) return c.randomUUID().replace(/-/g, "").slice(0, 16);
  return Math.random().toString(36).slice(2, 18);
}

/** Chaque case porte un `tid` : la vue « Mes tâches » coche la bonne case dans la page. */
export const TaskItemWithId = TaskItem.extend({
  addAttributes() {
    return {
      ...this.parent?.(),
      tid: {
        default: null,
        keepOnSplit: false,
        parseHTML: (el: HTMLElement) => el.getAttribute("data-tid"),
        renderHTML: (a: Record<string, unknown>) => (a.tid ? { "data-tid": a.tid } : {}),
      },
    };
  },
  addProseMirrorPlugins() {
    return [
      ...(this.parent?.() ?? []),
      new Plugin({
        key: new PluginKey("taskIds"),
        appendTransaction(transactions, _old, state) {
          if (!transactions.some((t) => t.docChanged)) return null;
          const seen = new Set<string>();
          let tr: Transaction | null = null;
          state.doc.descendants((node, pos) => {
            if (node.type.name !== "taskItem") return;
            const tid = node.attrs.tid as string | null;
            if (tid && !seen.has(tid)) {
              seen.add(tid);
              return;
            }
            const id = newId();
            seen.add(id);
            tr = (tr ?? state.tr).setNodeMarkup(pos, undefined, { ...node.attrs, tid: id });
          });
          return tr ? (tr as Transaction).setMeta("addToHistory", false) : null;
        },
      }),
    ];
  },
}).configure({
  nested: true,
  a11y: { checkboxLabel: (node, checked) => `${checked ? "Décocher" : "Cocher"} la tâche : ${node.textContent || "tâche vide"}` },
});

// ---------- Encadré ----------

export const CALLOUTS = {
  info: { icon: "💡", box: "border-teal/30 bg-teal/8", label: "Info" },
  ok: { icon: "✅", box: "border-ok/30 bg-ok/8", label: "Conseil" },
  warn: { icon: "⚠️", box: "border-accent/50 bg-accent/12", label: "Attention" },
  bad: { icon: "⛔", box: "border-bad/30 bg-bad/8", label: "Erreur à éviter" },
} as const;
export type CalloutTone = keyof typeof CALLOUTS;
const TONES = Object.keys(CALLOUTS) as CalloutTone[];

function CalloutView({ node, updateAttributes, editor }: ReactNodeViewProps) {
  const tone = (TONES.includes(node.attrs.tone) ? node.attrs.tone : "info") as CalloutTone;
  const next = TONES[(TONES.indexOf(tone) + 1) % TONES.length];
  return (
    <NodeViewWrapper className={`my-3 flex gap-3 rounded-2xl border p-3.5 ${CALLOUTS[tone].box}`}>
      <button
        type="button"
        contentEditable={false}
        className="h-7 w-7 shrink-0 rounded-lg text-lg leading-7 transition hover:bg-foreground/10"
        title={`${CALLOUTS[tone].label} — cliquer pour changer (${CALLOUTS[next].label})`}
        aria-label={`Type d'encadré : ${CALLOUTS[tone].label}. Changer`}
        onClick={() => editor.isEditable && updateAttributes({ tone: next })}
      >
        {CALLOUTS[tone].icon}
      </button>
      <NodeViewContent className="min-w-0 flex-1 [&>*+*]:mt-1.5" />
    </NodeViewWrapper>
  );
}

export const Callout = Node.create({
  name: "callout",
  group: "block",
  content: "block+",
  defining: true,
  addAttributes() {
    return {
      tone: { default: "info", parseHTML: (el) => el.getAttribute("data-tone") ?? "info", renderHTML: (a) => ({ "data-tone": a.tone }) },
    };
  },
  parseHTML() {
    return [{ tag: 'div[data-type="callout"]' }];
  },
  renderHTML({ HTMLAttributes }) {
    return ["div", mergeAttributes(HTMLAttributes, { "data-type": "callout" }), 0];
  },
  addNodeView() {
    return ReactNodeViewRenderer(CalloutView);
  },
});

// ---------- Graphique ----------

type Row = { label: string; value: number };
const SAMPLE_ROWS: Row[] = [
  { label: "Lun", value: 20 },
  { label: "Mar", value: 35 },
  { label: "Mer", value: 25 },
  { label: "Jeu", value: 50 },
  { label: "Ven", value: 40 },
];

function niceMax(value: number): number {
  if (value <= 0) return 1;
  const step = 10 ** Math.floor(Math.log10(value));
  return Math.ceil(value / step) * step;
}

function format(value: number): string {
  return value.toLocaleString("fr-FR", { maximumFractionDigits: 2 });
}

export function Chart({ kind, rows }: { kind: "bar" | "line"; rows: Row[] }) {
  const W = 600;
  const H = 230;
  const pad = { top: 22, right: 16, bottom: 34, left: 44 };
  const values = rows.map((r) => r.value);
  const max = niceMax(Math.max(0, ...values));
  const min = Math.min(0, ...values);
  const span = max - min || 1;
  const innerW = W - pad.left - pad.right;
  const innerH = H - pad.top - pad.bottom;
  const slot = innerW / Math.max(rows.length, 1);
  const y = (v: number) => pad.top + ((max - v) / span) * innerH;
  const x = (i: number) => pad.left + slot * i + slot / 2;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => min + span * t);
  const points = rows.map((r, i) => `${x(i)},${y(r.value)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-label="Graphique">
      {ticks.map((t) => (
        <g key={t}>
          <line x1={pad.left} x2={W - pad.right} y1={y(t)} y2={y(t)} className="stroke-border" strokeDasharray={t === 0 ? undefined : "3 5"} />
          <text x={pad.left - 8} y={y(t) + 4} textAnchor="end" className="fill-muted text-[11px]">
            {format(t)}
          </text>
        </g>
      ))}
      {kind === "bar"
        ? rows.map((r, i) => {
            const top = y(Math.max(r.value, 0));
            const height = Math.abs(y(r.value) - y(0));
            return (
              <g key={i}>
                <rect x={x(i) - slot * 0.3} y={top} width={slot * 0.6} height={Math.max(height, 1)} rx={6} className="fill-brand/80 transition hover:fill-brand" />
                <text x={x(i)} y={top - 6} textAnchor="middle" className="fill-foreground text-[11px] font-semibold">
                  {format(r.value)}
                </text>
              </g>
            );
          })
        : rows.length > 0 && (
            <g>
              <polyline points={points} fill="none" className="stroke-brand" strokeWidth={3} strokeLinejoin="round" strokeLinecap="round" />
              {rows.map((r, i) => (
                <g key={i}>
                  <circle cx={x(i)} cy={y(r.value)} r={5} className="fill-surface stroke-brand" strokeWidth={2.5} />
                  <text x={x(i)} y={y(r.value) - 10} textAnchor="middle" className="fill-foreground text-[11px] font-semibold">
                    {format(r.value)}
                  </text>
                </g>
              ))}
            </g>
          )}
      {rows.map((r, i) => (
        <text key={i} x={x(i)} y={H - 12} textAnchor="middle" className="fill-muted text-[11px]">
          {r.label.length > 12 ? `${r.label.slice(0, 11)}…` : r.label}
        </text>
      ))}
    </svg>
  );
}

function ChartView({ node, updateAttributes, editor }: ReactNodeViewProps) {
  const kind = node.attrs.kind === "line" ? "line" : "bar";
  const rows = (Array.isArray(node.attrs.rows) ? node.attrs.rows : []) as Row[];
  const title = (node.attrs.title as string) || "";
  const [editing, setEditing] = useState(false);
  const setRow = (i: number, patch: Partial<Row>) => updateAttributes({ rows: rows.map((r, k) => (k === i ? { ...r, ...patch } : r)) });
  return (
    <NodeViewWrapper className="my-4 rounded-2xl border border-border bg-surface p-4" data-drag-handle>
      <div contentEditable={false} className="flex flex-wrap items-center gap-2">
        <span aria-hidden className="text-lg">
          📊
        </span>
        {editing ? (
          <input
            className="field mt-0 max-w-xs flex-1 py-1.5 text-sm"
            value={title}
            maxLength={120}
            placeholder="Titre du graphique"
            onChange={(e) => updateAttributes({ title: e.target.value })}
          />
        ) : (
          <span className="font-semibold">{title || "Graphique"}</span>
        )}
        <span className="flex-1" />
        {editor.isEditable && (
          <>
            <span className="inline-flex overflow-hidden rounded-lg border border-border text-xs">
              {(["bar", "line"] as const).map((k) => (
                <button
                  key={k}
                  type="button"
                  className={`px-2.5 py-1 ${kind === k ? "bg-brand text-white" : "hover:bg-brand/10"}`}
                  onClick={() => updateAttributes({ kind: k })}
                >
                  {k === "bar" ? "Barres" : "Courbe"}
                </button>
              ))}
            </span>
            <button type="button" className="btn-secondary px-2.5 py-1 text-xs" onClick={() => setEditing((v) => !v)}>
              {editing ? "Terminer" : "Modifier les données"}
            </button>
          </>
        )}
      </div>
      <div contentEditable={false} className="mt-3">
        <Chart kind={kind} rows={rows} />
      </div>
      {editing && (
        <div contentEditable={false} className="mt-3 grid gap-1.5 sm:grid-cols-2">
          {rows.map((r, i) => (
            <div key={i} className="flex items-center gap-1.5">
              <input
                className="field mt-0 min-w-0 flex-1 py-1 text-sm"
                value={r.label}
                maxLength={40}
                aria-label={`Libellé ${i + 1}`}
                onChange={(e) => setRow(i, { label: e.target.value })}
              />
              <input
                type="number"
                className="field mt-0 w-24 py-1 text-sm"
                value={Number.isFinite(r.value) ? r.value : 0}
                aria-label={`Valeur ${i + 1}`}
                onChange={(e) => setRow(i, { value: Number(e.target.value) || 0 })}
              />
              <button
                type="button"
                className="rounded-lg px-1.5 text-muted hover:bg-bad/10 hover:text-bad"
                aria-label={`Retirer la ligne ${i + 1}`}
                onClick={() => updateAttributes({ rows: rows.filter((_, k) => k !== i) })}
              >
                ×
              </button>
            </div>
          ))}
          {rows.length < 24 && (
            <button
              type="button"
              className="rounded-lg border border-dashed border-border py-1 text-sm text-muted hover:border-brand hover:text-brand"
              onClick={() => updateAttributes({ rows: [...rows, { label: `Valeur ${rows.length + 1}`, value: 0 }] })}
            >
              + Ajouter une valeur
            </button>
          )}
        </div>
      )}
    </NodeViewWrapper>
  );
}

export const ChartBlock = Node.create({
  name: "chartBlock",
  group: "block",
  atom: true,
  draggable: true,
  addAttributes() {
    return { kind: { default: "bar" }, title: { default: "" }, rows: { default: SAMPLE_ROWS } };
  },
  parseHTML() {
    return [{ tag: 'div[data-type="chart"]' }];
  },
  renderHTML({ HTMLAttributes }) {
    return ["div", mergeAttributes({ "data-type": "chart" }, { "data-title": HTMLAttributes.title ?? "" })];
  },
  addNodeView() {
    return ReactNodeViewRenderer(ChartView);
  },
});

// ---------- Schéma de flux ----------

const SAMPLE_STEPS = ["Demande de prix", "Bon de commande", "Réception", "Facture fournisseur", "Paiement"];

export function Flow({ steps }: { steps: string[] }) {
  return (
    <ol className="flex flex-wrap items-center gap-y-3">
      {steps.map((step, i) => (
        <li key={i} className="flex items-center">
          <span className="flex items-center gap-2 rounded-xl border border-brand/30 bg-brand/8 px-3 py-2 text-sm font-semibold shadow-sm">
            <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-brand text-xs text-white dark:text-background">{i + 1}</span>
            {step || "…"}
          </span>
          {i < steps.length - 1 && (
            <svg viewBox="0 0 32 12" className="mx-1 h-3 w-8 shrink-0 text-brand/70" aria-hidden>
              <path d="M0 6h26M22 1l6 5-6 5" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          )}
        </li>
      ))}
    </ol>
  );
}

function FlowView({ node, updateAttributes, editor }: ReactNodeViewProps) {
  const steps = (Array.isArray(node.attrs.steps) ? node.attrs.steps : []) as string[];
  const [editing, setEditing] = useState(false);
  const move = (i: number, dir: -1 | 1) => {
    const j = i + dir;
    if (j < 0 || j >= steps.length) return;
    const copy = [...steps];
    [copy[i], copy[j]] = [copy[j], copy[i]];
    updateAttributes({ steps: copy });
  };
  return (
    <NodeViewWrapper className="my-4 rounded-2xl border border-border bg-surface p-4" data-drag-handle>
      <div contentEditable={false} className="mb-3 flex items-center gap-2">
        <span aria-hidden className="text-lg">
          🔀
        </span>
        <span className="font-semibold">Schéma de flux</span>
        <span className="flex-1" />
        {editor.isEditable && (
          <button type="button" className="btn-secondary px-2.5 py-1 text-xs" onClick={() => setEditing((v) => !v)}>
            {editing ? "Terminer" : "Modifier les étapes"}
          </button>
        )}
      </div>
      <div contentEditable={false}>
        <Flow steps={steps} />
      </div>
      {editing && (
        <div contentEditable={false} className="mt-3 space-y-1.5">
          {steps.map((s, i) => (
            <div key={i} className="flex items-center gap-1.5">
              <span className="w-5 text-right text-xs text-muted">{i + 1}.</span>
              <input
                className="field mt-0 min-w-0 flex-1 py-1 text-sm"
                value={s}
                maxLength={60}
                aria-label={`Étape ${i + 1}`}
                onChange={(e) => updateAttributes({ steps: steps.map((v, k) => (k === i ? e.target.value : v)) })}
              />
              <button type="button" className="rounded px-1 text-muted hover:text-brand" aria-label="Monter l'étape" onClick={() => move(i, -1)}>
                ↑
              </button>
              <button type="button" className="rounded px-1 text-muted hover:text-brand" aria-label="Descendre l'étape" onClick={() => move(i, 1)}>
                ↓
              </button>
              <button
                type="button"
                className="rounded px-1.5 text-muted hover:text-bad"
                aria-label={`Retirer l'étape ${i + 1}`}
                onClick={() => updateAttributes({ steps: steps.filter((_, k) => k !== i) })}
              >
                ×
              </button>
            </div>
          ))}
          {steps.length < 10 && (
            <button
              type="button"
              className="w-full rounded-lg border border-dashed border-border py-1 text-sm text-muted hover:border-brand hover:text-brand"
              onClick={() => updateAttributes({ steps: [...steps, `Étape ${steps.length + 1}`] })}
            >
              + Ajouter une étape
            </button>
          )}
        </div>
      )}
    </NodeViewWrapper>
  );
}

export const FlowBlock = Node.create({
  name: "flowBlock",
  group: "block",
  atom: true,
  draggable: true,
  addAttributes() {
    return { steps: { default: SAMPLE_STEPS } };
  },
  parseHTML() {
    return [{ tag: 'div[data-type="flow"]' }];
  },
  renderHTML() {
    return ["div", { "data-type": "flow" }];
  },
  addNodeView() {
    return ReactNodeViewRenderer(FlowView);
  },
});

// ---------- Image (publications) ----------

/** Seules les images envoyées sur la plateforme (réencodées par l'API) sont acceptées : jamais d'adresse externe. */
export const PLATFORM_IMAGE = /^\/backend\/medias\/[0-9a-f-]{36}$/;

/**
 * Bloc image des publications. Rendu en simple `<img>` : la source est vérifiée ici et par l'API
 * (app/notes_content.py, IMAGE_SRC). Le bloc-notes personnel ne l'utilise pas.
 */
export const PlatformImage = Node.create({
  name: "image",
  group: "block",
  atom: true,
  draggable: true,
  addAttributes() {
    return { src: { default: null }, alt: { default: "" } };
  },
  parseHTML() {
    return [{ tag: "img[src]", getAttrs: (el) => (PLATFORM_IMAGE.test((el as HTMLElement).getAttribute("src") ?? "") ? {} : false) }];
  },
  renderHTML({ HTMLAttributes }) {
    const src = PLATFORM_IMAGE.test(String(HTMLAttributes.src ?? "")) ? HTMLAttributes.src : "";
    return ["img", mergeAttributes(HTMLAttributes, { src, loading: "lazy", class: "note-image" })];
  },
});
