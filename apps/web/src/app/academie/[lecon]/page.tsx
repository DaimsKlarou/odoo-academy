"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { LessonSlides } from "@/components/lesson-slides";
import { RequireAuth } from "@/components/require-auth";
import { ApiError, api } from "@/lib/api";
import { moduleLabel } from "@/lib/modules";

type Lesson = {
  id: string;
  module: string;
  titre: string;
  duree_minutes: number;
  xp: number;
  contenu: string;
  lu: boolean;
  lecture_minimale_secondes: number;
  suivante: string | null;
};

function LessonView({ id }: { id: string }) {
  const router = useRouter();
  const [lesson, setLesson] = useState<Lesson | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [selection, setSelection] = useState("");
  const [noteSaved, setNoteSaved] = useState<string | null>(null);

  useEffect(() => {
    api<Lesson>(`/academie/lecons/${id}`).then(setLesson, (e: ApiError) => setError(e.message));
  }, [id]);

  // Sélection de texte dans le cours : proposer « Ajouter au bloc-notes ».
  useEffect(() => {
    const onChange = () => {
      const current = window.getSelection();
      const inLesson = current?.anchorNode && document.getElementById("lesson-content")?.contains(current.anchorNode);
      setSelection(inLesson ? current.toString().trim().slice(0, 5000) : "");
    };
    document.addEventListener("selectionchange", onChange);
    return () => document.removeEventListener("selectionchange", onChange);
  }, []);

  async function addToNotes() {
    if (!lesson || !selection) return;
    try {
      await api("/notes", {
        method: "POST",
        body: {
          title: lesson.titre.slice(0, 120),
          body: `> ${selection.replace(/\n/g, "\n> ")}\n\n${moduleLabel(lesson.module)}`,
        },
      });
      setNoteSaved("Ajouté au bloc-notes.");
    } catch (e) {
      setNoteSaved(e instanceof ApiError ? e.message : "Ajout impossible.");
    }
    window.getSelection()?.removeAllRanges();
  }

  // Fin du cours : le serveur vérifie le temps de lecture, puis ouvre la page des exercices.
  async function finish() {
    setBusy(true);
    setError(null);
    try {
      await api(`/academie/lecons/${id}/lue`, { method: "POST" });
      router.push(`/academie/${id}/exercices`);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Impossible de continuer.");
      setBusy(false);
    }
  }

  if (error && !lesson) return <p className="mx-auto max-w-3xl px-4 py-8 text-bad">{error}</p>;
  if (!lesson) return <p className="mx-auto max-w-3xl px-4 py-8 text-sm text-muted">Chargement…</p>;

  return (
    <>
      <div className="mx-auto max-w-4xl px-4 pt-4">
        <Link href="/academie" className="text-sm text-muted hover:text-foreground">
          ← Cours
        </Link>
      </div>
      <LessonSlides
        title={lesson.titre}
        module={moduleLabel(lesson.module)}
        minutes={lesson.duree_minutes}
        xp={lesson.xp}
        source={lesson.contenu}
        alreadyRead={lesson.lu}
        minSeconds={lesson.lecture_minimale_secondes}
        onFinish={finish}
        finishLabel="Passer aux exercices →"
        busy={busy}
        error={error}
      />
      <p className="mx-auto max-w-4xl px-4 pb-6 text-xs text-muted">
        Astuce : flèches ← → pour naviguer ; sélectionnez un passage pour l&apos;ajouter à votre bloc-notes.
      </p>
      {(selection || noteSaved) && (
        <div className="fixed right-4 bottom-20 z-40 flex items-center gap-3 md:bottom-6">
          {noteSaved && !selection && (
            <span className="panel px-3 py-2 text-sm" role="status">
              {noteSaved}
            </span>
          )}
          {selection && (
            <button type="button" className="btn-primary shadow-lg" onMouseDown={(e) => e.preventDefault()} onClick={addToNotes}>
              ✎ Ajouter au bloc-notes
            </button>
          )}
        </div>
      )}
    </>
  );
}

export default function LessonPage() {
  const params = useParams<{ lecon: string }>();
  return (
    <RequireAuth>
      <LessonView id={params.lecon} />
    </RequireAuth>
  );
}
