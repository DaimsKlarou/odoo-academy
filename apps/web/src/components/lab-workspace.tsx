"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError, type ApplyResult, type WorkspaceFile, type WorkspaceInfo } from "@/lib/api";

// L'éditeur (CodeMirror) n'est téléchargé que lorsque l'onglet « Code » d'un lab de développement s'affiche.
const CodeEditor = dynamic(() => import("@/components/code-editor"), {
  ssr: false,
  loading: () => <p className="p-4 text-sm text-muted">Chargement de l&apos;éditeur…</p>,
});

/** Délai entre la dernière frappe et l'enregistrement automatique. */
const AUTOSAVE_MS = 1500;

type Props = {
  sessionId: string;
  /** L'application redémarre Odoo : la page masque le cadre Odoo pendant ce temps. */
  onApplyingChange: (applying: boolean) => void;
  /** Le module a été mis à jour avec succès : la page recharge le cadre Odoo. */
  onApplied: () => void;
};

function message(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback;
}

function upsert(files: WorkspaceFile[], file: WorkspaceFile): WorkspaceFile[] {
  return [...files.filter((f) => f.path !== file.path), file];
}

/** Onglet « Code » d'un lab de développement : fichiers du module, éditeur, bouton « Appliquer ». */
export function LabWorkspace({ sessionId, onApplyingChange, onApplied }: Props) {
  const base = `/labs/sessions/${sessionId}/workspace`;
  const [info, setInfo] = useState<WorkspaceInfo | null>(null);
  const [current, setCurrent] = useState<string | null>(null);
  const [initial, setInitial] = useState("");
  const [loadCount, setLoadCount] = useState(0); // change à chaque ouverture : l'éditeur est recréé
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [applying, setApplying] = useState(false);
  const [result, setResult] = useState<ApplyResult | null>(null);
  const [newPath, setNewPath] = useState<string | null>(null); // null : formulaire « Nouveau fichier » fermé

  const content = useRef(""); // texte en cours dans l'éditeur
  const saved = useRef(""); // dernier texte enregistré sur le serveur
  const currentRef = useRef<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const chain = useRef<Promise<unknown>>(Promise.resolve()); // un seul enregistrement à la fois, dans l'ordre
  const openTicket = useRef(0); // ignore la réponse d'une ouverture dépassée par un clic plus récent

  /** Enregistre le fichier ouvert s'il a changé. Renvoie false si l'enregistrement a échoué. */
  const flush = useCallback((): Promise<boolean> => {
    clearTimeout(timer.current);
    const run = async (): Promise<boolean> => {
      const path = currentRef.current;
      const text = content.current;
      if (!path || text === saved.current) return true;
      setSaving(true);
      try {
        const file = await api<WorkspaceFile>(`${base}/file`, { method: "PUT", body: { path, content: text } });
        saved.current = text;
        setDirty(content.current !== text);
        setInfo((previous) => previous && { ...previous, files: upsert(previous.files, file) });
        setError(null);
        return true;
      } catch (err) {
        setError(message(err, "Enregistrement impossible."));
        return false;
      } finally {
        setSaving(false);
      }
    };
    const next = chain.current.then(run);
    chain.current = next;
    return next;
  }, [base]);

  const onChange = useCallback(
    (value: string) => {
      content.current = value;
      setDirty(value !== saved.current);
      clearTimeout(timer.current);
      timer.current = setTimeout(() => void flush(), AUTOSAVE_MS);
    },
    [flush],
  );

  const openFile = useCallback(
    async (path: string) => {
      if (path === currentRef.current) return;
      if (!(await flush())) return; // un enregistrement raté garde l'apprenant sur son fichier : rien n'est perdu
      const ticket = ++openTicket.current;
      try {
        const file = await api<{ path: string; content: string }>(`${base}/file?path=${encodeURIComponent(path)}`);
        if (ticket !== openTicket.current) return;
        currentRef.current = path;
        content.current = file.content;
        saved.current = file.content;
        setCurrent(path);
        setInitial(file.content);
        setDirty(false);
        setLoadCount((n) => n + 1);
        setError(null);
      } catch (err) {
        if (ticket === openTicket.current) setError(message(err, "Ce fichier ne peut pas être ouvert."));
      }
    },
    [base, flush],
  );

  // Chargement de la liste des fichiers, puis ouverture du fichier conseillé par le lab.
  useEffect(() => {
    let cancelled = false;
    api<WorkspaceInfo>(base).then(
      (data) => {
        if (cancelled) return;
        setInfo(data);
        const first = data.default_file ?? data.files[0]?.path;
        if (first) void openFile(first);
      },
      (err) => {
        if (!cancelled) setError(message(err, "L'espace de code est indisponible."));
      },
    );
    return () => {
      cancelled = true;
    };
  }, [base, openFile]);

  // Quitter l'onglet ou la page : on tente d'enregistrer ce qui reste.
  useEffect(
    () => () => {
      void flush();
    },
    [flush],
  );

  async function apply() {
    if (applying) return;
    setError(null);
    if (!(await flush())) return;
    setApplying(true);
    onApplyingChange(true);
    setResult(null);
    try {
      const outcome = await api<ApplyResult>(`${base}/apply`, { method: "POST" });
      setResult(outcome);
      if (outcome.ok) onApplied();
    } catch (err) {
      setError(message(err, "L'application a échoué."));
    } finally {
      setApplying(false);
      onApplyingChange(false);
    }
  }

  async function createFile(path: string) {
    const clean = path.trim();
    if (!clean) return;
    if (!(await flush())) return;
    try {
      const file = await api<WorkspaceFile>(`${base}/file`, { method: "PUT", body: { path: clean, content: "" } });
      setInfo((previous) => previous && { ...previous, files: upsert(previous.files, file) });
      setNewPath(null);
      currentRef.current = null; // force l'ouverture même si le chemin existait déjà
      await openFile(clean);
    } catch (err) {
      setError(message(err, "Création impossible."));
    }
  }

  async function removeFile() {
    if (!current || !info) return;
    if (!window.confirm(`Supprimer ${current} ? Cette action est définitive.`)) return;
    clearTimeout(timer.current);
    try {
      await api(`${base}/file?path=${encodeURIComponent(current)}`, { method: "DELETE" });
      const remaining = info.files.filter((f) => f.path !== current);
      setInfo({ ...info, files: remaining });
      currentRef.current = null;
      content.current = "";
      saved.current = "";
      setCurrent(null);
      setDirty(false);
      if (remaining[0]) await openFile(remaining[0].path);
    } catch (err) {
      setError(message(err, "Suppression impossible."));
    }
  }

  const groups = useMemo(() => {
    const byDirectory = new Map<string, WorkspaceFile[]>();
    for (const file of [...(info?.files ?? [])].sort((a, b) => a.path.localeCompare(b.path))) {
      const cut = file.path.lastIndexOf("/");
      const directory = cut < 0 ? "" : file.path.slice(0, cut);
      byDirectory.set(directory, [...(byDirectory.get(directory) ?? []), file]);
    }
    return [...byDirectory.entries()];
  }, [info]);

  const status = saving ? "Enregistrement…" : dirty ? "Modifications non enregistrées" : current ? "Enregistré" : "";

  return (
    <div className="flex min-h-[60vh] flex-1 flex-col lg:min-h-0">
      <div className="flex min-h-0 flex-1 flex-col md:flex-row">
        <nav
          aria-label="Fichiers du module"
          className="max-h-48 w-full shrink-0 overflow-y-auto border-b border-border bg-surface p-3 text-sm md:max-h-none md:w-64 md:border-b-0 md:border-r"
        >
          {groups.map(([directory, files]) => (
            <div key={directory} className="mb-3">
              <p className="truncate font-mono text-xs text-muted" title={directory || "/"}>
                {directory || "/"}
              </p>
              <ul className="mt-1">
                {files.map((file) => {
                  const name = file.path.slice(file.path.lastIndexOf("/") + 1);
                  const active = file.path === current;
                  return (
                    <li key={file.path}>
                      <button
                        type="button"
                        aria-current={active ? "true" : undefined}
                        onClick={() => void openFile(file.path)}
                        className={`block w-full truncate rounded px-2 py-1 text-left font-mono text-xs ${
                          active ? "bg-brand/15 font-semibold text-foreground" : "text-muted hover:bg-brand/10 hover:text-foreground"
                        }`}
                      >
                        {name}
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
          {newPath === null ? (
            <button
              type="button"
              className="text-xs font-medium text-brand"
              onClick={() => setNewPath(`${info?.modules[0] ?? ""}/`)}
            >
              + Nouveau fichier
            </button>
          ) : (
            <form
              className="space-y-2"
              onSubmit={(event) => {
                event.preventDefault();
                void createFile(newPath);
              }}
            >
              <label className="block text-xs text-muted">
                Chemin du fichier
                <input
                  autoFocus
                  value={newPath}
                  onChange={(event) => setNewPath(event.target.value)}
                  className="mt-1 block w-full rounded border border-border bg-background px-2 py-1 font-mono text-xs text-foreground"
                  spellCheck={false}
                />
              </label>
              <div className="flex gap-2">
                <button type="submit" className="btn-primary px-2 py-1 text-xs">
                  Créer
                </button>
                <button type="button" className="btn-secondary px-2 py-1 text-xs" onClick={() => setNewPath(null)}>
                  Annuler
                </button>
              </div>
            </form>
          )}
        </nav>

        <div className="flex min-w-0 flex-1 flex-col">
          <div className="flex items-center justify-between gap-3 border-b border-border bg-surface px-3 py-1.5 text-xs">
            <span className="truncate font-mono">{current ?? "Aucun fichier ouvert"}</span>
            <span className="flex shrink-0 items-center gap-3">
              <span aria-live="polite" className={dirty && !saving ? "text-accent" : "text-muted"}>
                {status}
              </span>
              {current && (
                <button type="button" className="text-muted hover:text-bad" onClick={() => void removeFile()}>
                  Supprimer
                </button>
              )}
            </span>
          </div>
          <div className="relative min-h-[240px] flex-1">
            {current ? (
              <CodeEditor
                key={`${current}:${loadCount}`}
                path={current}
                initial={initial}
                onChange={onChange}
                onSave={() => void flush()}
              />
            ) : (
              <p className="p-4 text-sm text-muted">Choisissez un fichier dans la liste.</p>
            )}
          </div>
        </div>
      </div>

      <div className="max-h-[45%] shrink-0 overflow-y-auto border-t border-border bg-surface px-4 py-3">
        <div className="flex flex-wrap items-center gap-3">
          <button type="button" className="btn-primary" disabled={applying || !info} onClick={() => void apply()}>
            {applying ? "Application en cours…" : "Appliquer"}
          </button>
          <p className="text-xs text-muted">
            Vos fichiers sont enregistrés automatiquement. « Appliquer » installe ou met à jour le module, puis redémarre
            Odoo (une dizaine de secondes). Échap puis Tab : quitter l&apos;éditeur au clavier.
          </p>
        </div>
        {error && (
          <p role="alert" className="mt-3 text-sm text-bad">
            {error}
          </p>
        )}
        {result && (
          <div
            role="status"
            className={`mt-3 rounded-lg border p-3 text-sm ${result.ok ? "border-ok/40 bg-ok/10" : "border-bad/40 bg-bad/10"}`}
          >
            <p className="font-medium">
              {result.ok ? "✓" : "✗"} {result.summary}{" "}
              <span className="font-normal text-muted">({result.seconds} s)</span>
            </p>
            {result.output.length > 0 && (
              <pre className="mt-2 max-h-40 overflow-auto whitespace-pre-wrap break-words rounded bg-term-bg p-2 font-mono text-xs text-term-text">
                {result.output.join("\n")}
              </pre>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
