"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import { LessonNotes } from "@/components/lesson-notes";
import { LessonSlides, parseSlides } from "@/components/lesson-slides";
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
  const [index, setIndex] = useState(0);
  const [selection, setSelection] = useState("");
  const [noteSaved, setNoteSaved] = useState<string | null>(null);
  const [notesVersion, setNotesVersion] = useState(0);
  const slides = useMemo(() => parseSlides(lesson?.contenu ?? ""), [lesson]);

  useEffect(() => {
    api<Lesson>(`/academie/lecons/${id}`).then(
      (data) => {
        setLesson(data);
        // Lien depuis le bloc-notes : /academie/<leçon>?diapo=3 ouvre directement la diapositive de la note.
        const diapo = Number(new URLSearchParams(window.location.search).get("diapo"));
        if (Number.isInteger(diapo) && diapo > 0) setIndex(Math.min(diapo, parseSlides(data.contenu).length + 1));
      },
      (e: ApiError) => setError(e.message),
    );
  }, [id]);

  // Le message « Ajouté à vos notes » s'efface de lui-même.
  useEffect(() => {
    if (!noteSaved) return;
    const timer = setTimeout(() => setNoteSaved(null), 3500);
    return () => clearTimeout(timer);
  }, [noteSaved]);

  const jump = useCallback((to: number) => {
    setIndex(to);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, []);

  // Sélection de texte dans la diapositive : proposer de l'ajouter aux notes de cette diapo.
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
        body: { title: lesson.titre.slice(0, 120), body: `« ${selection} »`, lesson_id: lesson.id, slide: index },
      });
      setNoteSaved("Ajouté à vos notes.");
      setNotesVersion((v) => v + 1);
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

  const moduleName = moduleLabel(lesson.module);
  return (
    <>
      <div className="mx-auto flex w-full max-w-6xl items-center gap-3 px-3 pt-4 sm:px-4">
        <Link href="/academie" className="shrink-0 text-sm text-muted hover:text-foreground">
          ← Cours
        </Link>
        <span aria-hidden className="text-border">
          /
        </span>
        <span className="min-w-0 truncate text-sm font-medium">{lesson.titre}</span>
      </div>
      <LessonSlides
        title={lesson.titre}
        module={moduleName}
        minutes={lesson.duree_minutes}
        xp={lesson.xp}
        slides={slides}
        index={index}
        onIndex={setIndex}
        alreadyRead={lesson.lu}
        minSeconds={lesson.lecture_minimale_secondes}
        onFinish={finish}
        finishLabel="Passer aux exercices →"
        busy={busy}
        error={error}
      />
      <LessonNotes
        lessonId={lesson.id}
        lessonTitle={lesson.titre}
        module={moduleName}
        minutes={lesson.duree_minutes}
        xp={lesson.xp}
        slides={slides}
        index={index}
        onJump={jump}
        version={notesVersion}
      />
      {(selection || noteSaved) && (
        <div className="fixed right-4 bottom-20 z-40 flex items-center gap-3 md:bottom-6">
          {noteSaved && !selection && (
            <span className="panel px-3 py-2 text-sm" role="status">
              {noteSaved}
            </span>
          )}
          {selection && (
            <button type="button" className="btn-primary shadow-lg" onMouseDown={(e) => e.preventDefault()} onClick={addToNotes}>
              ✎ Ajouter à mes notes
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
