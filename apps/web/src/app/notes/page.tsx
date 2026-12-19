"use client";

/**
 * Bloc-notes façon Notion : pages et sous-pages (3 niveaux) avec icône, favoris, recherche, enregistrement
 * automatique, vue « Mes tâches » et export Markdown. Les notes prises dans le lecteur de cours sont rangées
 * à part (« Notes des cours ») et gardent le lien vers leur diapositive.
 */

import type { JSONContent } from "@tiptap/react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useDismiss } from "@/components/notes/blocks";
import { NoteEditor } from "@/components/notes/note-editor";
import { TasksView } from "@/components/notes/tasks-view";
import { RequireAuth } from "@/components/require-auth";
import { ApiError, api } from "@/lib/api";
import { markdownToDoc } from "@/lib/notes-markdown";

type Summary = {
  id: string;
  title: string;
  icon: string | null;
  parent_id: string | null;
  pinned: boolean;
  lesson_id: string | null;
  slide: number | null;
  updated_at: string;
  extrait: string;
  blocs: boolean;
};
type Full = Summary & { body: string; content: JSONContent | null; created_at: string };
type Patch = { title?: string; content?: JSONContent; icon?: string | null; pinned?: boolean; parent_id?: string | null };
type Status = "idle" | "pending" | "saving" | "saved" | "error";
type View = "accueil" | "page" | "taches";

const EMPTY_DOC: JSONContent = { type: "doc", content: [{ type: "paragraph" }] };
const UNTITLED = "Sans titre";
const MAX_DEPTH = 3;
const ICONS = [
  "📝", "📚", "✅", "📌", "💡", "🎯", "📊", "🗂️", "🧾", "🛒", "📦", "💰", "🏭", "👥", "🧮", "⚙️",
  "🔧", "🧪", "🚀", "⭐", "🔥", "📅", "📈", "🧭", "🤝", "📣", "🏷️", "🧠", "🎓", "🌍", "🔒", "❤️",
]; // prettier-ignore
const INDENT = ["pl-1", "pl-5", "pl-9"];

function download(name: string, content: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = Object.assign(document.createElement("a"), { href: url, download: name });
  link.click();
  URL.revokeObjectURL(url);
}

function fileName(title: string): string {
  const base = title.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-zA-Z0-9]+/g, "-").replace(/^-|-$/g, "");
  return `${(base || "page").toLowerCase().slice(0, 60)}.md`;
}

function summaryOf(note: Full): Summary {
  const { id, title, icon, parent_id, pinned, lesson_id, slide, updated_at, extrait, blocs } = note;
  return { id, title, icon, parent_id, pinned, lesson_id, slide, updated_at, extrait, blocs };
}

function when(iso: string): string {
  return new Date(iso).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

/** Pages parentes d'une page, de la racine vers elle. */
function chainOf(list: Summary[], id: string | null | undefined): Summary[] {
  const chain: Summary[] = [];
  let cursor = list.find((p) => p.id === id)?.parent_id ?? null;
  while (cursor && chain.length < MAX_DEPTH) {
    const parent = list.find((p) => p.id === cursor);
    if (!parent) break;
    chain.unshift(parent);
    cursor = parent.parent_id;
  }
  return chain;
}

const STATUS_TEXT: Record<Status, string> = {
  idle: "",
  pending: "Modifications en cours…",
  saving: "Enregistrement…",
  saved: "Enregistré",
  error: "Non enregistré",
};

type TreeProps = {
  page: Summary;
  level: number;
  showChildren?: boolean;
  childrenOf: Map<string | null, Summary[]>;
  expanded: Set<string>;
  currentId: string | null;
  onToggle: (id: string) => void;
  onOpen: (id: string) => void;
  onAdd: (parentId: string) => void;
};

function TreeRow({ page, level, showChildren = true, childrenOf, expanded, currentId, onToggle, onOpen, onAdd }: TreeProps) {
  const kids = showChildren ? (childrenOf.get(page.id) ?? []) : [];
  const open = expanded.has(page.id);
  const active = currentId === page.id;
  return (
    <li>
      <div
        className={`group flex items-center gap-0.5 rounded-lg pr-1 text-sm ${INDENT[Math.min(level, 2)]} ${
          active ? "bg-brand/12 font-semibold text-brand" : "text-foreground/85 hover:bg-foreground/5"
        }`}
      >
        {kids.length ? (
          <button
            type="button"
            aria-label={open ? `Replier ${page.title}` : `Déplier ${page.title}`}
            aria-expanded={open}
            className="grid h-5 w-5 shrink-0 place-items-center rounded text-xs text-muted hover:bg-foreground/10"
            onClick={() => onToggle(page.id)}
          >
            <span className={`inline-block transition ${open ? "rotate-90" : ""}`}>▸</span>
          </button>
        ) : (
          <span className="w-5 shrink-0" />
        )}
        <button type="button" className="flex min-w-0 flex-1 items-center gap-1.5 py-1.5 text-left" onClick={() => onOpen(page.id)}>
          <span aria-hidden className="shrink-0">
            {page.icon ?? "📄"}
          </span>
          <span className="truncate">{page.title}</span>
          {page.lesson_id && <span className="shrink-0 text-xs font-normal text-muted">· diapo {page.slide ?? 0}</span>}
        </button>
        {level < MAX_DEPTH - 1 && showChildren && (
          <button
            type="button"
            aria-label={`Ajouter une sous-page à ${page.title}`}
            title="Ajouter une sous-page"
            className="grid h-6 w-6 shrink-0 place-items-center rounded text-muted opacity-0 group-hover:opacity-100 hover:bg-foreground/10 hover:text-brand focus:opacity-100"
            onClick={() => onAdd(page.id)}
          >
            ＋
          </button>
        )}
      </div>
      {open && kids.length > 0 && (
        <ul>
          {kids.map((k) => (
            <TreeRow
              key={k.id}
              page={k}
              level={level + 1}
              childrenOf={childrenOf}
              expanded={expanded}
              currentId={currentId}
              onToggle={onToggle}
              onOpen={onOpen}
              onAdd={onAdd}
            />
          ))}
        </ul>
      )}
    </li>
  );
}

function Notes() {
  const [pages, setPages] = useState<Summary[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [view, setView] = useState<View>("accueil");
  const [current, setCurrent] = useState<Full | null>(null);
  const [doc, setDoc] = useState<JSONContent | null>(null);
  const [title, setTitle] = useState("");
  const [fresh, setFresh] = useState(false);
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Summary[] | null>(null);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [navOpen, setNavOpen] = useState(false);
  const [lessonsOpen, setLessonsOpen] = useState(false);

  const pagesRef = useRef<Summary[]>([]);
  const pending = useRef<{ id: string; patch: Patch } | null>(null);
  const peek = () => pending.current;
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => {
    pagesRef.current = pages;
  }, [pages]);

  // ---------- Enregistrement automatique ----------

  const flush = useCallback(async () => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
    const job = pending.current;
    if (!job) return;
    pending.current = null;
    setStatus("saving");
    const known = pagesRef.current.find((p) => p.id === job.id);
    const body = { ...job.patch, title: (job.patch.title ?? known?.title ?? UNTITLED).trim() || UNTITLED };
    try {
      const saved = await api<Full>(`/notes/${job.id}`, { method: "PUT", body });
      setPages((all) => all.map((p) => (p.id === saved.id ? summaryOf(saved) : p)));
      setCurrent((c) => (c && c.id === saved.id ? { ...c, ...summaryOf(saved), body: saved.body } : c));
      setStatus(peek() ? "pending" : "saved");
      setError(null);
    } catch (e) {
      // On garde la modification pour la prochaine tentative (sans écraser une saisie plus récente).
      const later = peek();
      const newer = later?.id === job.id ? later.patch : {};
      pending.current = { id: job.id, patch: { ...job.patch, ...newer } };
      setStatus("error");
      setError(e instanceof ApiError ? e.message : "Connexion perdue : la page n'est pas enregistrée.");
    }
  }, []);

  const queue = useCallback(
    (id: string, patch: Patch, now = false) => {
      if (pending.current && pending.current.id !== id) void flush();
      pending.current = { id, patch: { ...(pending.current?.id === id ? pending.current.patch : {}), ...patch } };
      setStatus("pending");
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => void flush(), now ? 0 : 800);
    },
    [flush],
  );

  useEffect(() => {
    const onHide = () => {
      if (document.visibilityState === "hidden") void flush();
    };
    const onPageHide = () => void flush();
    document.addEventListener("visibilitychange", onHide);
    window.addEventListener("pagehide", onPageHide);
    return () => {
      document.removeEventListener("visibilitychange", onHide);
      window.removeEventListener("pagehide", onPageHide);
      void flush();
    };
  }, [flush]);

  // ---------- Navigation ----------

  const setUrl = (search: string) => window.history.replaceState(null, "", `/notes${search}`);

  const ancestorsOf = useCallback((id: string | null | undefined): Summary[] => chainOf(pagesRef.current, id), []);

  const openPage = useCallback(
    async (id: string) => {
      await flush();
      try {
        const full = await api<Full>(`/notes/${id}`);
        setCurrent(full);
        setTitle(full.title);
        setDoc(full.content ?? markdownToDoc(full.body));
        setFresh(false);
        setView("page");
        setNavOpen(false);
        setError(null);
        setStatus("idle");
        setExpanded((s) => new Set([...s, ...ancestorsOf(id).map((a) => a.id)]));
        if (full.lesson_id && !full.parent_id) setLessonsOpen(true);
        setUrl(`?page=${id}`);
      } catch (e) {
        setError(e instanceof ApiError ? e.message : "Page introuvable.");
      }
    },
    [flush, ancestorsOf],
  );

  async function showTasks() {
    await flush();
    setView("taches");
    setCurrent(null);
    setNavOpen(false);
    setUrl("?vue=taches");
  }

  async function goHome() {
    await flush();
    setView("accueil");
    setCurrent(null);
    setUrl("");
  }

  useEffect(() => {
    api<Summary[]>("/notes")
      .then((list) => {
        setPages(list);
        pagesRef.current = list;
        setLoaded(true);
        const params = new URLSearchParams(window.location.search);
        const page = params.get("page");
        if (page) void openPage(page);
        else if (params.get("vue") === "taches") setView("taches");
      })
      .catch(() => {
        setLoaded(true);
        setError("Bloc-notes indisponible pour le moment.");
      });
  }, [openPage]);

  useEffect(() => {
    const q = query.trim();
    const id = setTimeout(
      () => {
        if (!q) setResults(null);
        else api<Summary[]>(`/notes?q=${encodeURIComponent(q)}`).then(setResults, () => setResults([]));
      },
      q ? 250 : 0,
    );
    return () => clearTimeout(id);
  }, [query]);

  // ---------- Actions ----------

  async function createPage(parentId: string | null = null) {
    await flush();
    try {
      const full = await api<Full>("/notes", { method: "POST", body: { title: UNTITLED, content: EMPTY_DOC, parent_id: parentId } });
      setPages((all) => [summaryOf(full), ...all]);
      if (parentId) setExpanded((s) => new Set([...s, parentId]));
      setCurrent(full);
      setTitle("");
      setDoc(EMPTY_DOC);
      setFresh(true);
      setView("page");
      setNavOpen(false);
      setStatus("idle");
      setError(null);
      setUrl(`?page=${full.id}`);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Création impossible.");
    }
  }

  function changeTitle(value: string) {
    if (!current) return;
    setTitle(value);
    const shown = value.trim() || UNTITLED;
    setPages((all) => all.map((p) => (p.id === current.id ? { ...p, title: shown } : p)));
    queue(current.id, { title: shown });
  }

  const currentId = current?.id ?? null;
  const onDocChange = useCallback(
    (next: JSONContent) => {
      if (currentId) queue(currentId, { content: next });
    },
    [currentId, queue],
  );

  function patchMeta(patch: Patch) {
    if (!current) return;
    setCurrent({ ...current, ...patch } as Full);
    setPages((all) => all.map((p) => (p.id === current.id ? ({ ...p, ...patch } as Summary) : p)));
    queue(current.id, patch, true);
  }

  function descendants(id: string): string[] {
    const out: string[] = [];
    const walk = (pid: string) =>
      pagesRef.current
        .filter((p) => p.parent_id === pid)
        .forEach((child) => {
          out.push(child.id);
          walk(child.id);
        });
    walk(id);
    return out;
  }

  async function removePage() {
    if (!current) return;
    const subs = descendants(current.id);
    const label = current.title || UNTITLED;
    const question = subs.length
      ? `Supprimer « ${label} » et ses ${subs.length} sous-page${subs.length > 1 ? "s" : ""} ? Cette action est définitive.`
      : `Supprimer « ${label} » ? Cette action est définitive.`;
    if (!window.confirm(question)) return;
    if (timer.current) clearTimeout(timer.current);
    pending.current = null;
    try {
      await api(`/notes/${current.id}`, { method: "DELETE" });
      const gone = new Set([current.id, ...subs]);
      const parent = current.parent_id;
      setPages((all) => all.filter((p) => !gone.has(p.id)));
      setStatus("idle");
      if (parent) void openPage(parent);
      else {
        setCurrent(null);
        setView("accueil");
        setUrl("");
      }
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Suppression impossible.");
    }
  }

  async function exportPage() {
    if (!current) return;
    await flush();
    const full = await api<Full>(`/notes/${current.id}`);
    download(fileName(full.title), `# ${full.icon ? `${full.icon} ` : ""}${full.title}\n\n${full.body}\n`, "text/markdown");
  }

  async function exportAll() {
    await flush();
    const all = await api<(Summary & { body: string })[]>("/notes?complet=true");
    const markdown = all.map((n) => `# ${n.icon ? `${n.icon} ` : ""}${n.title}\n\n${n.body}\n`).join("\n---\n\n");
    download("bloc-notes-kairos.md", markdown, "text/markdown");
  }

  // ---------- Arbre ----------

  const childrenOf = useMemo(() => {
    const map = new Map<string | null, Summary[]>();
    for (const p of pages) map.set(p.parent_id, [...(map.get(p.parent_id) ?? []), p]);
    for (const list of map.values()) list.sort((a, b) => a.title.localeCompare(b.title, "fr"));
    return map;
  }, [pages]);

  const roots = (childrenOf.get(null) ?? []).filter((p) => !p.lesson_id);
  const lessons = useMemo(() => {
    const map = new Map<string, Summary[]>();
    for (const n of childrenOf.get(null) ?? []) {
      if (n.lesson_id) map.set(n.lesson_id, [...(map.get(n.lesson_id) ?? []), n]);
    }
    for (const list of map.values()) list.sort((a, b) => (a.slide ?? 0) - (b.slide ?? 0));
    return [...map.entries()];
  }, [childrenOf]);
  const lessonCount = lessons.reduce((n, [, list]) => n + list.length, 0);
  const favorites = pages.filter((p) => p.pinned);
  const recent = [...pages].sort((a, b) => b.updated_at.localeCompare(a.updated_at)).slice(0, 6);
  const crumbs = current ? chainOf(pages, current.id) : [];
  const depth = crumbs.length;
  const subPages = current ? (childrenOf.get(current.id) ?? []) : [];

  const toggle = (id: string) => setExpanded((s) => (s.has(id) ? new Set([...s].filter((x) => x !== id)) : new Set([...s, id])));
  const tree = {
    childrenOf,
    expanded,
    currentId,
    onToggle: toggle,
    onOpen: (id: string) => void openPage(id),
    onAdd: (id: string) => void createPage(id),
  };
  const pill = "rounded-full border border-border px-2.5 py-0.5 font-medium transition hover:border-brand hover:text-brand";

  return (
    <div className="mx-auto grid w-full max-w-7xl gap-6 px-4 py-6 md:grid-cols-[17rem_minmax(0,1fr)]">
      <div className="flex items-center gap-2 md:hidden">
        <button type="button" className="btn-secondary px-3 py-1.5 text-sm" aria-expanded={navOpen} onClick={() => setNavOpen((v) => !v)}>
          ☰ Pages
        </button>
        <button type="button" className="btn-secondary px-3 py-1.5 text-sm" onClick={() => void showTasks()}>
          ✅ Tâches
        </button>
        <span className="flex-1" />
        <button type="button" className="btn-primary px-3 py-1.5 text-sm" onClick={() => void createPage()}>
          ＋ Page
        </button>
      </div>

      <aside
        className={`${navOpen ? "block" : "hidden"} md:sticky md:top-20 md:block md:max-h-[calc(100dvh-6.5rem)] md:self-start md:overflow-y-auto md:pr-1`}
        aria-label="Pages du bloc-notes"
      >
        <button type="button" onClick={() => void goHome()} className="label px-2 hover:text-brand">
          Bloc-notes
        </button>
        <input
          type="search"
          className="field mt-2 py-2 text-sm"
          placeholder="Rechercher dans les notes…"
          aria-label="Rechercher dans les notes"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <div className="mt-3 space-y-0.5">
          <button
            type="button"
            onClick={() => void showTasks()}
            className={`flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-sm ${view === "taches" ? "bg-brand/12 font-semibold text-brand" : "hover:bg-foreground/5"}`}
          >
            <span aria-hidden>✅</span> Mes tâches
          </button>
          <button type="button" onClick={() => void createPage()} className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-sm hover:bg-foreground/5">
            <span aria-hidden className="font-bold text-brand">
              ＋
            </span>
            Nouvelle page
          </button>
        </div>

        {results ? (
          <section className="mt-5">
            <p className="label px-2">Résultats</p>
            {results.length === 0 ? (
              <p className="px-2 pt-2 text-sm text-muted">Aucune note ne correspond.</p>
            ) : (
              <ul className="mt-1.5 space-y-0.5">
                {results.map((r) => (
                  <li key={r.id}>
                    <button type="button" onClick={() => void openPage(r.id)} className="w-full rounded-lg px-2 py-1.5 text-left hover:bg-foreground/5">
                      <span className="block truncate text-sm font-medium">
                        {r.icon ?? "📄"} {r.title}
                      </span>
                      {r.extrait && <span className="line-clamp-2 text-xs text-muted">{r.extrait}</span>}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        ) : (
          <>
            {favorites.length > 0 && (
              <section className="mt-5">
                <p className="label px-2">Favoris</p>
                <ul className="mt-1.5 space-y-0.5">
                  {favorites.map((p) => (
                    <TreeRow key={p.id} page={p} level={0} showChildren={false} {...tree} />
                  ))}
                </ul>
              </section>
            )}
            <section className="mt-5">
              <p className="label px-2">Pages</p>
              {loaded && roots.length === 0 ? (
                <p className="px-2 pt-2 text-sm text-muted">Aucune page pour l&apos;instant.</p>
              ) : (
                <ul className="mt-1.5 space-y-0.5">
                  {roots.map((p) => (
                    <TreeRow key={p.id} page={p} level={0} {...tree} />
                  ))}
                </ul>
              )}
            </section>
            {lessons.length > 0 && (
              <section className="mt-5">
                <button
                  type="button"
                  className="label flex items-center gap-1 px-2 hover:text-brand"
                  aria-expanded={lessonsOpen}
                  onClick={() => setLessonsOpen((v) => !v)}
                >
                  <span className={`inline-block transition ${lessonsOpen ? "rotate-90" : ""}`}>▸</span> Notes des cours ({lessonCount})
                </button>
                {lessonsOpen && (
                  <div className="mt-1.5 space-y-2">
                    {lessons.map(([lesson, notes]) => (
                      <div key={lesson}>
                        <p className="truncate px-2 text-xs font-semibold text-muted">🎓 {lesson}</p>
                        <ul className="space-y-0.5">
                          {notes.map((p) => (
                            <TreeRow key={p.id} page={p} level={0} {...tree} />
                          ))}
                        </ul>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            )}
          </>
        )}
        {pages.length > 0 && (
          <button type="button" className="mt-6 px-2 text-xs text-muted underline-offset-4 hover:text-brand hover:underline" onClick={() => void exportAll()}>
            ⬇ Exporter tout le bloc-notes (.md)
          </button>
        )}
      </aside>

      <main className="min-w-0">
        {error && (
          <p className="mb-4 flex items-center gap-3 rounded-xl border border-bad/30 bg-bad/10 px-3 py-2 text-sm text-bad" role="alert">
            {error}
            {status === "error" && (
              <button type="button" className="font-semibold underline" onClick={() => void flush()}>
                Réessayer
              </button>
            )}
          </p>
        )}
        {view === "taches" ? (
          <TasksView onOpen={(id) => void openPage(id)} />
        ) : view === "page" && current && doc ? (
          <article className="mx-auto w-full max-w-3xl">
            <nav className="flex min-h-6 flex-wrap items-center gap-1 text-xs text-muted" aria-label="Chemin de la page">
              <button type="button" className="hover:text-brand" onClick={() => void goHome()}>
                Bloc-notes
              </button>
              {crumbs.map((a) => (
                <span key={a.id} className="flex items-center gap-1">
                  <span aria-hidden>/</span>
                  <button type="button" className="max-w-40 truncate hover:text-brand" onClick={() => void openPage(a.id)}>
                    {a.icon ?? "📄"} {a.title}
                  </button>
                </span>
              ))}
              <span className="flex-1" />
              <span className={status === "error" ? "text-bad" : ""} aria-live="polite">
                {STATUS_TEXT[status]}
              </span>
            </nav>

            <header className="mt-4">
              <IconPicker icon={current.icon} onPick={(icon) => patchMeta({ icon })} />
              <input
                key={current.id}
                className="mt-2 w-full bg-transparent text-3xl font-bold tracking-tight outline-none placeholder:text-muted/50 sm:text-4xl"
                placeholder={UNTITLED}
                aria-label="Titre de la page"
                maxLength={120}
                autoFocus={fresh}
                value={title}
                onChange={(e) => changeTitle(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    document.querySelector<HTMLElement>(".note-doc")?.focus();
                  }
                }}
              />
              <div className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-2 text-xs text-muted">
                <span className="mr-1">Modifiée le {when(current.updated_at)}</span>
                <button
                  type="button"
                  aria-pressed={current.pinned}
                  onClick={() => patchMeta({ pinned: !current.pinned })}
                  className={current.pinned ? "rounded-full border border-accent/60 bg-accent/15 px-2.5 py-0.5 font-medium text-foreground" : pill}
                >
                  {current.pinned ? "★ Favori" : "☆ Favori"}
                </button>
                {depth < MAX_DEPTH - 1 && (
                  <button type="button" className={pill} onClick={() => void createPage(current.id)}>
                    ＋ Sous-page
                  </button>
                )}
                <MoveMenu
                  current={current}
                  pages={pages}
                  className={pill}
                  isDescendant={(id) => id === current.id || descendants(current.id).includes(id)}
                  depthOf={(id) => chainOf(pages, id).length}
                  subtreeDepth={() => {
                    const walk = (id: string): number => Math.max(0, ...(childrenOf.get(id) ?? []).map((c) => 1 + walk(c.id)));
                    return walk(current.id);
                  }}
                  onMove={(parent) => patchMeta({ parent_id: parent })}
                />
                <button type="button" className={pill} onClick={() => void exportPage()}>
                  ⬇ Markdown
                </button>
                <button type="button" className={`${pill} hover:border-bad hover:text-bad`} onClick={() => void removePage()}>
                  Supprimer
                </button>
              </div>
              {current.lesson_id && (
                <Link
                  href={`/academie/${current.lesson_id}?diapo=${current.slide ?? 0}`}
                  className="mt-3 inline-flex items-center gap-1.5 rounded-xl border border-brand/30 bg-brand/8 px-3 py-1.5 text-sm font-medium text-brand hover:bg-brand/15"
                >
                  🎓 Ouvrir le cours à la diapositive {current.slide ?? 0} →
                </Link>
              )}
              {subPages.length > 0 && (
                <div className="mt-4 flex flex-wrap gap-2">
                  {subPages.map((s) => (
                    <button key={s.id} type="button" className="panel flex items-center gap-1.5 px-3 py-1.5 text-sm" onClick={() => void openPage(s.id)}>
                      {s.icon ?? "📄"} <span className="max-w-48 truncate">{s.title}</span>
                    </button>
                  ))}
                </div>
              )}
            </header>

            <div className="mt-6">
              <NoteEditor key={current.id} initial={doc} onChange={onDocChange} />
            </div>
          </article>
        ) : (
          <Home loaded={loaded} recent={recent} onNew={() => void createPage()} onTasks={() => void showTasks()} onOpen={(id) => void openPage(id)} />
        )}
      </main>
    </div>
  );
}

type HomeProps = { loaded: boolean; recent: Summary[]; onNew: () => void; onTasks: () => void; onOpen: (id: string) => void };

function Home({ loaded, recent, onNew, onTasks, onOpen }: HomeProps) {
  return (
    <div className="mx-auto w-full max-w-3xl">
      <p className="label">Kairos Académie</p>
      <h1 className="mt-1 text-3xl font-bold tracking-tight">Bloc-notes</h1>
      <p className="mt-2 text-muted">
        Des pages à votre façon : titres, listes de tâches avec échéances, tableaux, encadrés, graphiques et schémas de flux. Tapez{" "}
        <kbd className="rounded border border-border bg-surface px-1.5 font-mono text-xs">/</kbd> dans une page pour tout insérer.
      </p>
      <div className="mt-6 grid gap-3 sm:grid-cols-2">
        <button type="button" className="panel flex items-start gap-3 p-4 text-left" onClick={onNew}>
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-brand/10 text-xl" aria-hidden>
            📝
          </span>
          <span>
            <span className="block font-semibold">Nouvelle page</span>
            <span className="block text-sm text-muted">Une fiche de révision, un compte rendu, un plan de projet…</span>
          </span>
        </button>
        <button type="button" className="panel flex items-start gap-3 p-4 text-left" onClick={onTasks}>
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-ok/10 text-xl" aria-hidden>
            ✅
          </span>
          <span>
            <span className="block font-semibold">Mes tâches</span>
            <span className="block text-sm text-muted">Les cases à cocher de toutes vos pages, rangées par échéance.</span>
          </span>
        </button>
      </div>
      {loaded && recent.length > 0 && (
        <section className="mt-8">
          <h2 className="label">Modifiées récemment</h2>
          <ul className="mt-2 grid gap-2 sm:grid-cols-2">
            {recent.map((p) => (
              <li key={p.id}>
                <button type="button" className="panel w-full p-3 text-left" onClick={() => onOpen(p.id)}>
                  <span className="block truncate font-medium">
                    {p.icon ?? "📄"} {p.title}
                  </span>
                  <span className="mt-0.5 line-clamp-2 text-xs text-muted">{p.extrait || "Page vide"}</span>
                  <span className="mt-1 block text-[11px] text-muted/80">{when(p.updated_at)}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function IconPicker({ icon, onPick }: { icon: string | null; onPick: (icon: string | null) => void }) {
  const [open, setOpen] = useState(false);
  const close = useCallback(() => setOpen(false), []);
  const ref = useDismiss(open, close);
  const choose = (value: string | null) => {
    onPick(value);
    setOpen(false);
  };
  return (
    <div className="relative inline-block" ref={ref as React.RefObject<HTMLDivElement>}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-label={icon ? "Changer l'icône de la page" : "Ajouter une icône"}
        className={icon ? "rounded-xl px-1 text-5xl leading-none transition hover:bg-foreground/5" : "rounded-lg px-2 py-1 text-xs text-muted hover:bg-foreground/5 hover:text-brand"}
      >
        {icon ?? "☺ Ajouter une icône"}
      </button>
      {open && (
        <div className="panel absolute top-full left-0 z-40 mt-2 w-72 p-2 shadow-xl">
          <div className="grid grid-cols-8 gap-0.5">
            {ICONS.map((e) => (
              <button key={e} type="button" className="grid h-8 w-8 place-items-center rounded-lg text-lg hover:bg-brand/10" onClick={() => choose(e)}>
                {e}
              </button>
            ))}
          </div>
          {icon && (
            <button type="button" className="mt-2 w-full rounded-lg py-1 text-xs text-muted hover:bg-foreground/5" onClick={() => choose(null)}>
              Retirer l&apos;icône
            </button>
          )}
        </div>
      )}
    </div>
  );
}

type MoveProps = {
  current: Full;
  pages: Summary[];
  className: string;
  isDescendant: (id: string) => boolean;
  depthOf: (id: string) => number;
  subtreeDepth: () => number;
  onMove: (parent: string | null) => void;
};

function MoveMenu({ current, pages, className, isDescendant, depthOf, subtreeDepth, onMove }: MoveProps) {
  const [open, setOpen] = useState(false);
  const close = useCallback(() => setOpen(false), []);
  const ref = useDismiss(open, close);
  const below = open ? subtreeDepth() : 0;
  const targets = open ? pages.filter((p) => p.id !== current.parent_id && !isDescendant(p.id) && depthOf(p.id) + 1 + below < MAX_DEPTH) : [];
  const choose = (parent: string | null) => {
    onMove(parent);
    setOpen(false);
  };
  return (
    <div className="relative" ref={ref as React.RefObject<HTMLDivElement>}>
      <button type="button" className={className} aria-expanded={open} onClick={() => setOpen((v) => !v)}>
        ↪ Déplacer
      </button>
      {open && (
        <div className="panel absolute top-full left-0 z-40 mt-2 max-h-72 w-64 overflow-y-auto p-1.5 text-sm text-foreground shadow-xl">
          <p className="label px-2 pt-1 pb-1">Ranger dans…</p>
          {current.parent_id && (
            <button type="button" className="w-full rounded-lg px-2 py-1.5 text-left hover:bg-brand/10" onClick={() => choose(null)}>
              ⤒ Racine du bloc-notes
            </button>
          )}
          {targets.map((p) => (
            <button key={p.id} type="button" className="w-full truncate rounded-lg px-2 py-1.5 text-left hover:bg-brand/10" onClick={() => choose(p.id)}>
              {p.icon ?? "📄"} {p.title}
            </button>
          ))}
          {targets.length === 0 && !current.parent_id && <p className="px-2 py-1.5 text-muted">Aucune autre page disponible.</p>}
        </div>
      )}
    </div>
  );
}

export default function NotesPage() {
  return (
    <RequireAuth>
      <Notes />
    </RequireAuth>
  );
}
