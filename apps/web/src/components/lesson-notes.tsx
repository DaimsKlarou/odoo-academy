"use client";

/**
 * Espace sous le lecteur de cours : « Mes notes » (notes liées à la leçon et à la diapo, comme l'horodatage
 * d'une vidéo ; un clic ramène à la diapo) et « Présentation » (plan du cours, raccourcis).
 *
 * Les notes s'écrivent avec l'éditeur du bloc-notes (gras, titres, cases à cocher, menu « / ») : ce sont les mêmes
 * pages, et leurs cases à cocher rejoignent la vue « Tâches ». Une ancienne note Markdown est convertie à l'affichage.
 */
import { ClockIcon, PencilSquareIcon, SparklesIcon, TrashIcon } from "@heroicons/react/24/outline";
import type { JSONContent } from "@tiptap/react";
import Link from "next/link";
import { type KeyboardEvent, useEffect, useState } from "react";
import { type Slide, slideLabel } from "@/components/lesson-slides";
import { NoteEditor } from "@/components/notes/note-editor";
import { ApiError, api } from "@/lib/api";
import { markdownToDoc } from "@/lib/notes-markdown";

export type LessonNote = {
  id: string;
  title: string;
  body: string;
  lesson_id: string | null;
  slide: number | null;
  updated_at: string;
  /** Contenu en blocs (null : ancienne note Markdown, convertie à l'affichage). */
  content?: JSONContent | null;
};

type Props = {
  lessonId: string;
  lessonTitle: string;
  module: string;
  minutes: number;
  xp: number;
  slides: Slide[];
  index: number;
  onJump: (index: number) => void;
  /** Change quand une note est ajoutée ailleurs (sélection de texte dans la diapo) : recharger la liste. */
  version: number;
};

const EMPTY: JSONContent = { type: "doc", content: [{ type: "paragraph" }] };
/** Blocs qui comptent même sans texte (une note faite d'un seul graphique ou d'un séparateur n'est pas vide). */
const SOLID = new Set(["horizontalRule", "chartBlock", "flowBlock", "dateChip", "image", "table"]);
const PLACEHOLDER = "Ce que vous voulez retenir de cette diapositive… (« / » pour un titre, une case à cocher, une liste)";

function bySlide(a: LessonNote, b: LessonNote): number {
  return (a.slide ?? 0) - (b.slide ?? 0) || a.updated_at.localeCompare(b.updated_at);
}

function docOf(note: LessonNote): JSONContent {
  return note.content ?? (markdownToDoc(note.body) as JSONContent);
}

function hasContent(node: JSONContent | null | undefined): boolean {
  if (!node) return false;
  if (node.type === "text") return Boolean(node.text?.trim());
  if (node.type && SOLID.has(node.type)) return true;
  return (node.content ?? []).some(hasContent);
}

/** Ctrl (ou Cmd) + Entrée enregistre, comme avant. */
function onSaveKey(save: () => void) {
  return (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
      event.preventDefault();
      save();
    }
  };
}

// Les longues lignes se replient au lieu d'élargir la page. Pas de défilement sur les zones de saisie : la barre
// d'insertion de l'éditeur (collante) se placerait alors dans la zone, par-dessus le texte.
const WRAP = "min-w-0 [overflow-wrap:anywhere]";
const NOTE_BOX = `${WRAP} overflow-x-auto`; // affichage seul : un tableau défile dans sa note

export function LessonNotes({ lessonId, lessonTitle, module, minutes, xp, slides, index, onJump, version }: Props) {
  const [tab, setTab] = useState<"notes" | "plan">("notes");
  const [notes, setNotes] = useState<LessonNote[]>([]);
  const [draft, setDraft] = useState<JSONContent>(EMPTY);
  const [composer, setComposer] = useState(0); // change après l'enregistrement : éditeur vidé
  const [editing, setEditing] = useState<{ id: string; doc: JSONContent } | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<LessonNote[]>(`/notes?lecon=${encodeURIComponent(lessonId)}`).then(setNotes, () => setNotes([]));
  }, [lessonId, version]);

  async function add() {
    if (!hasContent(draft) || busy) return;
    setBusy(true);
    setMessage(null);
    try {
      const note = await api<LessonNote>("/notes", {
        method: "POST",
        body: { title: lessonTitle.slice(0, 120), content: draft, lesson_id: lessonId, slide: index },
      });
      setNotes((all) => [...all, note].sort(bySlide));
      setDraft(EMPTY);
      setComposer((n) => n + 1);
    } catch (e) {
      setMessage(e instanceof ApiError ? e.message : "Enregistrement impossible.");
    }
    setBusy(false);
  }

  async function saveEdit(note: LessonNote) {
    if (!editing || !hasContent(editing.doc)) return;
    try {
      const saved = await api<LessonNote>(`/notes/${note.id}`, {
        method: "PUT",
        body: { title: note.title, content: editing.doc },
      });
      setNotes((all) => all.map((n) => (n.id === saved.id ? saved : n)));
      setEditing(null);
    } catch (e) {
      setMessage(e instanceof ApiError ? e.message : "Modification impossible.");
    }
  }

  async function remove(note: LessonNote) {
    if (!window.confirm("Supprimer cette note ?")) return;
    try {
      await api(`/notes/${note.id}`, { method: "DELETE" });
      setNotes((all) => all.filter((n) => n.id !== note.id));
    } catch (e) {
      setMessage(e instanceof ApiError ? e.message : "Suppression impossible.");
    }
  }

  const tabClass = (active: boolean) =>
    `-mb-px border-b-2 px-1 pb-2.5 text-sm font-semibold transition sm:text-base ${
      active ? "border-brand text-foreground" : "border-transparent text-muted hover:text-foreground"
    }`;

  return (
    <section className="mx-auto w-full min-w-0 max-w-6xl px-3 pt-6 pb-10 sm:px-4" aria-label="Notes et présentation du cours">
      <div className="flex gap-6 border-b border-border" role="tablist">
        <button type="button" role="tab" aria-selected={tab === "notes"} className={tabClass(tab === "notes")} onClick={() => setTab("notes")}>
          Mes notes{notes.length > 0 && <span className="ml-1.5 rounded-full bg-brand/15 px-2 text-xs text-brand">{notes.length}</span>}
        </button>
        <button type="button" role="tab" aria-selected={tab === "plan"} className={tabClass(tab === "plan")} onClick={() => setTab("plan")}>
          Présentation
        </button>
      </div>

      {tab === "notes" ? (
        <div className="mt-5 min-w-0">
          {/* Rédaction : toute la largeur ; les notes déjà prises s'affichent en dessous. */}
          <p className="flex min-w-0 items-center gap-2 text-sm font-semibold">
            <PencilSquareIcon aria-hidden className="h-5 w-5 shrink-0 text-brand" />
            <span className="shrink-0">Note sur</span>
            <span className="min-w-0 truncate text-brand">{slideLabel(slides, index)}</span>
          </p>
          <div className={`mt-2 rounded-2xl border border-border bg-surface px-4 py-3 ${WRAP}`} onKeyDown={onSaveKey(() => void add())}>
            <NoteEditor key={composer} initial={EMPTY} onChange={setDraft} ariaLabel="Nouvelle note" placeholder={PLACEHOLDER} compact />
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <button type="button" className="btn-primary" disabled={!hasContent(draft) || busy} onClick={add}>
              Enregistrer la note
            </button>
            <span className="text-xs text-muted">Ctrl + Entrée · sélectionnez du texte pour le mettre en forme · ou surlignez un passage de la diapo</span>
          </div>
          {message && <p className="mt-2 text-sm text-bad">{message}</p>}

          <div className="mt-8">
            {notes.length === 0 ? (
              <p className="rounded-2xl border border-dashed border-border p-6 text-center text-sm text-muted">
                Aucune note pour ce cours. Vos notes s&apos;affichent ici, rangées par diapositive.
              </p>
            ) : (
              <ol className="space-y-3">
                {notes.map((note) => (
                  <li key={note.id} className="panel min-w-0 p-4">
                    <div className="flex min-w-0 items-center gap-2">
                      <button
                        type="button"
                        onClick={() => onJump(note.slide ?? 0)}
                        className="min-w-0 truncate rounded-full bg-brand/10 px-3 py-0.5 text-xs font-bold text-brand transition hover:bg-brand hover:text-white"
                        title="Revenir à cette diapositive"
                      >
                        {slideLabel(slides, note.slide ?? 0)}
                      </button>
                      <span className="flex-1" />
                      <button
                        type="button"
                        aria-label="Modifier la note"
                        className="shrink-0 rounded-lg p-1 text-muted hover:bg-brand/10 hover:text-brand"
                        onClick={() => setEditing({ id: note.id, doc: docOf(note) })}
                      >
                        <PencilSquareIcon className="h-4 w-4" />
                      </button>
                      <button
                        type="button"
                        aria-label="Supprimer la note"
                        className="shrink-0 rounded-lg p-1 text-muted hover:bg-bad/10 hover:text-bad"
                        onClick={() => remove(note)}
                      >
                        <TrashIcon className="h-4 w-4" />
                      </button>
                    </div>
                    {editing?.id === note.id ? (
                      <div className="mt-2">
                        <div
                          className={`rounded-xl border border-border bg-background px-3 py-2 ${WRAP}`}
                          onKeyDown={onSaveKey(() => void saveEdit(note))}
                        >
                          <NoteEditor
                            key={`edit-${note.id}`}
                            initial={editing.doc}
                            onChange={(doc) => setEditing({ id: note.id, doc })}
                            autoFocus
                            compact
                            ariaLabel="Texte de la note"
                          />
                        </div>
                        <div className="mt-2 flex gap-2">
                          <button
                            type="button"
                            className="btn-primary px-3 py-1.5 text-sm"
                            disabled={!hasContent(editing.doc)}
                            onClick={() => saveEdit(note)}
                          >
                            Enregistrer
                          </button>
                          <button type="button" className="btn-secondary px-3 py-1.5 text-sm" onClick={() => setEditing(null)}>
                            Annuler
                          </button>
                        </div>
                      </div>
                    ) : (
                      // Le paragraphe vide que l'éditeur garde toujours en fin de document ne laisse pas de blanc.
                      <div className={`mt-2 text-sm leading-relaxed ${NOTE_BOX} [&_.ProseMirror>p:last-child:has(>br:only-child)]:hidden`}>
                        <NoteEditor key={`${note.id}-${note.updated_at}`} initial={docOf(note)} readOnly ariaLabel="Note" />
                      </div>
                    )}
                  </li>
                ))}
              </ol>
            )}
            <Link href="/notes" className="mt-3 inline-block text-sm text-brand underline-offset-4 hover:underline">
              Tout mon bloc-notes →
            </Link>
          </div>
        </div>
      ) : (
        <div className="mt-5 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
          <div>
            <h2 className="text-xl font-bold">{lessonTitle}</h2>
            <p className="mt-1 text-muted">{module}</p>
            <ul className="mt-4 flex flex-wrap gap-2">
              <li className="chip px-3 py-1 text-sm">
                <ClockIcon aria-hidden className="h-4 w-4" /> {minutes} min
              </li>
              <li className="chip px-3 py-1 text-sm">
                <SparklesIcon aria-hidden className="h-4 w-4 text-accent" /> {xp} XP
              </li>
            </ul>
            <p className="mt-5 text-sm text-muted">
              Raccourcis : flèches ← → pour changer de diapositive, Échap pour quitter le mode large. Sur mobile, faites
              glisser la diapositive.
            </p>
          </div>
          <ol className="space-y-1">
            {slides.map((s, i) => (
              <li key={i}>
                <button
                  type="button"
                  onClick={() => onJump(i + 1)}
                  className={`flex w-full items-center gap-3 rounded-xl px-3 py-2 text-left transition hover:bg-brand/10 ${
                    index === i + 1 ? "bg-brand/10 font-semibold text-brand" : ""
                  }`}
                >
                  <span className="w-6 font-mono text-xs text-muted">{String(i + 1).padStart(2, "0")}</span>
                  <span className="min-w-0 truncate">{s.title}</span>
                </button>
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );
}
