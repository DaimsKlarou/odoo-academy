"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { ApiError, api } from "@/lib/api";
import { moduleLabel } from "@/lib/modules";

type Lesson = {
  id: string;
  module: string;
  titre: string;
  xp: number;
  lab: string | null;
  suivante: string | null;
  questions: { id: string; enonce: string; choix: string[] }[];
};

type Result = {
  score: number;
  passed: boolean;
  xp_awarded: number;
  results: { id: string; correct: boolean; bonne_reponse: number; explication: string }[];
};

function Exercises({ id }: { id: string }) {
  const [lesson, setLesson] = useState<Lesson | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [result, setResult] = useState<Result | null>(null);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    api<Lesson>(`/academie/lecons/${id}/exercices`).then(setLesson, (e: ApiError) => setError(e.message));
  }, [id]);

  async function submit() {
    setSending(true);
    setError(null);
    try {
      setResult(await api<Result>(`/academie/lecons/${id}/reponses`, { method: "POST", body: { answers } }));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "La correction a échoué.");
    } finally {
      setSending(false);
    }
  }

  function retry() {
    setResult(null);
    setAnswers({});
  }

  if (error && !lesson) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-8">
        <p className="text-bad">{error}</p>
        <Link href={`/academie/${id}`} className="btn-primary mt-4">
          Lire le cours
        </Link>
      </div>
    );
  }
  if (!lesson) return <p className="mx-auto max-w-3xl px-4 py-8 text-sm text-muted">Chargement…</p>;

  const byId = Object.fromEntries((result?.results ?? []).map((r) => [r.id, r]));
  const complete = lesson.questions.every((q) => answers[q.id] !== undefined);

  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <Link href={`/academie/${lesson.id}`} className="text-sm text-muted hover:text-foreground">
        ← Revoir le cours
      </Link>
      <p className="label mt-4">
        {moduleLabel(lesson.module)} · Exercices · {lesson.xp} XP
      </p>
      <h1 className="mt-1 text-2xl font-bold sm:text-3xl">{lesson.titre}</h1>
      <section className="mt-6">
        <h2 className="text-lg font-semibold">Vérifiez ce que vous avez retenu</h2>
        <p className="text-sm text-muted">70 % de bonnes réponses pour valider la leçon.</p>
        <ol className="mt-4 space-y-4">
          {lesson.questions.map((q, qi) => {
            const r = byId[q.id];
            return (
              <li key={q.id} className="panel p-4">
                <fieldset disabled={!!result}>
                  <legend className="font-medium">
                    {qi + 1}. {q.enonce}
                  </legend>
                  <div className="mt-3 space-y-2">
                    {q.choix.map((choice, ci) => {
                      const chosen = answers[q.id] === ci;
                      const tone = r
                        ? ci === r.bonne_reponse
                          ? "border-ok bg-ok/10"
                          : chosen
                            ? "border-bad bg-bad/10"
                            : "border-border"
                        : chosen
                          ? "border-brand bg-brand/10"
                          : "border-border hover:border-brand";
                      return (
                        <label key={ci} className={`flex cursor-pointer gap-2 rounded-lg border p-2 text-sm ${tone}`}>
                          <input
                            type="radio"
                            name={q.id}
                            checked={chosen}
                            onChange={() => setAnswers((a) => ({ ...a, [q.id]: ci }))}
                          />
                          {choice}
                        </label>
                      );
                    })}
                  </div>
                </fieldset>
                {r && (
                  <p className={`mt-3 text-sm ${r.correct ? "text-ok" : "text-bad"}`}>
                    {r.correct ? "✓ Juste." : "✗ Pas tout à fait."} {r.explication}
                  </p>
                )}
              </li>
            );
          })}
        </ol>

        {error && <p className="mt-4 text-sm text-bad">{error}</p>}
        {!result && (
          <button type="button" className="btn-primary mt-6" disabled={!complete || sending} onClick={submit}>
            {sending ? "Correction…" : "Valider mes réponses"}
          </button>
        )}
        {result && (
          <div className={`panel mt-6 border-l-4 p-5 ${result.passed ? "border-l-ok" : "border-l-bad"}`}>
            <p className="text-lg font-semibold">
              {result.passed ? "Leçon validée" : "Pas encore"} · {result.score} %
            </p>
            {result.xp_awarded > 0 && <p className="text-sm text-ok">+{result.xp_awarded} XP</p>}
            <div className="mt-4 flex flex-wrap gap-3">
              {!result.passed && (
                <button type="button" className="btn-secondary" onClick={retry}>
                  Réessayer
                </button>
              )}
              {result.passed && lesson.lab && (
                <Link href={`/labs/${lesson.lab}`} target="_blank" rel="noopener" className="btn-primary">
                  Mettre en pratique dans le lab →
                </Link>
              )}
              {result.passed && lesson.suivante && (
                <Link href={`/academie/${lesson.suivante}`} className="btn-primary">
                  Leçon suivante →
                </Link>
              )}
              <Link href="/academie" className="btn-secondary">
                Retour aux cours
              </Link>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}

export default function ExercisesPage() {
  const params = useParams<{ lecon: string }>();
  return (
    <RequireAuth>
      <Exercises id={params.lecon} />
    </RequireAuth>
  );
}
