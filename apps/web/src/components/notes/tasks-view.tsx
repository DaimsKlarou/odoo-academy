"use client";

/** Vue « Mes tâches » : cases non cochées de toutes les pages, rangées par échéance (en retard, aujourd'hui…). */

import { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { type DueState, dueLabel, dueState } from "@/components/notes/blocks";
import { ApiError, api } from "@/lib/api";

export type NoteTask = { id: number; note_id: string; note_title: string; note_icon: string | null; text: string; due_at: string | null };

const GROUPS: { key: DueState; title: string; tone: string; empty?: string }[] = [
  { key: "retard", title: "En retard", tone: "text-bad" },
  { key: "aujourdhui", title: "Aujourd'hui", tone: "text-foreground" },
  { key: "avenir", title: "À venir", tone: "text-teal" },
  { key: "aucune", title: "Sans échéance", tone: "text-muted" },
];

const CHIP: Record<DueState, string> = {
  retard: "border-bad/40 bg-bad/10 text-bad",
  aujourdhui: "border-accent/50 bg-accent/15",
  avenir: "border-teal/40 bg-teal/10 text-teal",
  aucune: "border-border text-muted",
};

export function TasksView({ onOpen }: { onOpen: (noteId: string) => void }) {
  const [tasks, setTasks] = useState<NoteTask[] | null>(null);
  const [done, setDone] = useState<NoteTask | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<NoteTask[]>("/notes/taches").then(setTasks, () => setError("Tâches indisponibles pour le moment."));
  }, []);
  useEffect(load, [load]);

  async function check(task: NoteTask, value: boolean) {
    try {
      await api(`/notes/taches/${task.id}`, { method: "POST", body: { done: value } });
      if (value) {
        setTasks((all) => (all ?? []).filter((t) => t.id !== task.id));
        setDone(task);
      } else {
        setDone(null);
        load();
      }
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Modification impossible.");
    }
  }

  const now = new Date();
  const byGroup = (key: DueState) => (tasks ?? []).filter((t) => dueState(t.due_at, now) === key);
  return (
    <div className="mx-auto w-full max-w-3xl">
      <p className="label">Bloc-notes</p>
      <h1 className="mt-1 flex items-center gap-3 text-3xl font-bold tracking-tight">
        <span aria-hidden>✅</span> Mes tâches
      </h1>
      <p className="mt-2 text-sm text-muted">
        Toutes les cases à cocher de vos pages. Ajoutez une échéance avec « / » puis « date » : à l&apos;heure dite, la cloche
        vous prévient (et un e-mail part si les e-mails sont configurés).
      </p>
      {error && <p className="mt-4 rounded-xl border border-bad/30 bg-bad/10 px-3 py-2 text-sm text-bad">{error}</p>}
      {tasks === null ? (
        <p className="mt-8 text-sm text-muted">Chargement…</p>
      ) : tasks.length === 0 ? (
        <div className="panel mt-8 p-8 text-center">
          <p className="text-4xl" aria-hidden>
            🎉
          </p>
          <p className="mt-2 font-semibold">Rien à faire pour l&apos;instant.</p>
          <p className="mt-1 text-sm text-muted">Créez une liste de tâches dans une page : elle apparaîtra ici.</p>
        </div>
      ) : (
        <div className="mt-6 space-y-7">
          {GROUPS.map((group) => {
            const list = byGroup(group.key);
            if (!list.length) return null;
            return (
              <section key={group.key} aria-label={group.title}>
                <h2 className={`flex items-center gap-2 text-sm font-bold tracking-wide uppercase ${group.tone}`}>
                  {group.title}
                  <span className="rounded-full bg-border/60 px-2 text-xs text-muted">{list.length}</span>
                </h2>
                <ul className="mt-2 divide-y divide-border overflow-hidden rounded-2xl border border-border bg-surface">
                  {list.map((task) => (
                    <li key={task.id} className="flex items-start gap-3 px-4 py-3">
                      <input
                        type="checkbox"
                        className="mt-1 h-4 w-4 shrink-0 cursor-pointer accent-brand"
                        aria-label={`Terminer : ${task.text}`}
                        onChange={() => check(task, true)}
                      />
                      <div className="min-w-0 flex-1">
                        <p className="text-sm leading-relaxed">{task.text}</p>
                        <div className="mt-1 flex flex-wrap items-center gap-2 text-xs">
                          {task.due_at && (
                            <span className={`rounded-full border px-2 py-0.5 font-semibold ${CHIP[group.key]}`}>⏰ {dueLabel(task.due_at, now)}</span>
                          )}
                          <button type="button" className="truncate text-muted hover:text-brand hover:underline" onClick={() => onOpen(task.note_id)}>
                            {task.note_icon ?? "📄"} {task.note_title}
                          </button>
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
            );
          })}
        </div>
      )}
      {done &&
        createPortal(
        <div className="panel fixed bottom-6 left-1/2 z-50 flex -translate-x-1/2 items-center gap-3 px-4 py-2.5 text-sm shadow-xl" role="status">
          <span className="max-w-[16rem] truncate">✓ « {done.text} » terminée</span>
          <button type="button" className="font-semibold text-brand hover:underline" onClick={() => check(done, false)}>
            Annuler
          </button>
          <button type="button" aria-label="Fermer" className="text-muted" onClick={() => setDone(null)}>
            ×
          </button>
        </div>,
          document.body,
        )}
    </div>
  );
}
