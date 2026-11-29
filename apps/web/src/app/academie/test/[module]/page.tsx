"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { ApiError, api } from "@/lib/api";
import { moduleLabel } from "@/lib/modules";

type Test = {
  attempt_id: string;
  deadline: string;
  pass_mark: number;
  questions: { id: string; enonce: string; choix: string[] }[];
};

type Result = {
  score: number;
  total: number;
  pass_mark: number;
  passed: boolean;
  expired: boolean;
  retry_after_minutes: number | null;
};

function remaining(deadline: string, now: number): number {
  return Math.max(0, Math.floor((new Date(deadline).getTime() - now) / 1000));
}

function PlacementTest({ module }: { module: string }) {
  const [started, setStarted] = useState(false);
  const [test, setTest] = useState<Test | null>(null);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const sending = useRef(false);

  async function start() {
    setError(null);
    setStarted(true);
    try {
      setTest(await api<Test>(`/academie/modules/${module}/test`, { method: "POST" }));
    } catch (e) {
      setStarted(false);
      setError(e instanceof ApiError ? e.message : "Le test n'a pas pu démarrer.");
    }
  }

  async function submit() {
    if (!test || sending.current) return;
    sending.current = true;
    try {
      setResult(
        await api<Result>(`/academie/tests/${test.attempt_id}/reponses`, { method: "POST", body: { answers } }),
      );
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "L'envoi a échoué.");
    } finally {
      sending.current = false;
    }
  }

  // Toujours la dernière version de submit (réponses à jour) pour l'envoi automatique.
  const submitRef = useRef(submit);
  useEffect(() => {
    submitRef.current = submit;
  });

  // Compte à rebours ; envoi automatique à la fin du temps.
  useEffect(() => {
    if (!test || result) return;
    const timer = setInterval(() => {
      const current = Date.now();
      setNow(current);
      if (remaining(test.deadline, current) === 0) {
        clearInterval(timer);
        void submitRef.current();
      }
    }, 1000);
    return () => clearInterval(timer);
  }, [test, result]);

  const seconds = test ? remaining(test.deadline, now) : 0;

  const title = `Test de niveau · ${moduleLabel(module)}`;

  if (result) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-8">
        <p className="label">{title}</p>
        <div className={`panel mt-4 border-l-4 p-6 ${result.passed ? "border-l-ok" : "border-l-bad"}`}>
          <h1 className="text-2xl font-semibold">
            {result.passed ? "Niveau débutant validé" : result.expired ? "Temps écoulé" : "Pas encore"}
          </h1>
          <p className="mt-2">
            {result.score} / {result.total} bonnes réponses ({result.pass_mark} nécessaires).
          </p>
          {result.passed ? (
            <p className="mt-2 text-sm text-muted">
              Les leçons débutant du module sont validées. Le lab reste à faire pour gagner son XP.
            </p>
          ) : (
            <p className="mt-2 text-sm text-muted">
              Nouvel essai possible dans {result.retry_after_minutes} min. En attendant, suivez les leçons du module.
            </p>
          )}
          <Link href="/academie" className="btn-primary mt-5">
            Retour aux cours
          </Link>
        </div>
      </div>
    );
  }

  if (!test) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-8">
        <Link href="/academie" className="text-sm text-muted hover:text-foreground">
          ← Cours
        </Link>
        <p className="label mt-4">{title}</p>
        <h1 className="mt-1 text-2xl font-semibold">Vous connaissez déjà ce module ?</h1>
        <ul className="mt-4 list-disc space-y-1 pl-5 text-sm">
          <li>15 questions tirées au hasard, 20 minutes.</li>
          <li>12 bonnes réponses valident le niveau débutant du module.</li>
          <li>En cas d&apos;échec, nouvel essai possible après 30 minutes.</li>
          <li>Le test est envoyé automatiquement à la fin du temps.</li>
        </ul>
        {error && <p className="mt-4 text-sm text-bad">{error}</p>}
        <button type="button" className="btn-primary mt-6" disabled={started} onClick={start}>
          {started ? "Préparation…" : "Commencer le test"}
        </button>
      </div>
    );
  }

  const answered = Object.keys(answers).length;
  const minutes = Math.floor(seconds / 60);
  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <div className="sticky top-0 z-10 -mx-4 flex items-center justify-between border-b border-border bg-background/95 px-4 py-3">
        <p className="label">{title}</p>
        <p className={`font-mono text-lg ${seconds < 120 ? "text-bad" : ""}`} aria-live="polite">
          {minutes}:{String(seconds % 60).padStart(2, "0")}
        </p>
      </div>
      <ol className="mt-6 space-y-4">
        {test.questions.map((q, qi) => (
          <li key={q.id} className="panel p-4">
            <fieldset>
              <legend className="font-medium">
                {qi + 1}. {q.enonce}
              </legend>
              <div className="mt-3 space-y-2">
                {q.choix.map((choice, ci) => {
                  const chosen = answers[q.id] === ci;
                  return (
                    <label
                      key={ci}
                      className={`flex cursor-pointer gap-2 rounded-lg border p-2 text-sm ${
                        chosen ? "border-brand bg-brand/10" : "border-border hover:border-brand"
                      }`}
                    >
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
          </li>
        ))}
      </ol>
      {error && <p className="mt-4 text-sm text-bad">{error}</p>}
      <div className="mt-6 flex items-center gap-4">
        <button type="button" className="btn-primary" onClick={submit}>
          Envoyer mes réponses
        </button>
        <span className="text-sm text-muted">
          {answered} / {test.questions.length} répondues
        </span>
      </div>
    </div>
  );
}

export default function PlacementTestPage() {
  const params = useParams<{ module: string }>();
  return (
    <RequireAuth>
      <PlacementTest module={params.module} />
    </RequireAuth>
  );
}
