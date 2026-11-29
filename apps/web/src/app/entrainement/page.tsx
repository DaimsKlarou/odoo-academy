"use client";

import { useCallback, useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";
import { moduleLabel } from "@/lib/modules";

type Serie = { modules: string[]; questions: { id: string; enonce: string; choix: string[] }[] };
type Result = { score: number; results: { id: string; correct: boolean; bonne_reponse: number; explication: string }[] };

function Training() {
  const [module, setModule] = useState("");
  const [serie, setSerie] = useState<Serie | null>(null);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [result, setResult] = useState<Result | null>(null);

  const draw = useCallback((m: string) => {
    api<Serie>(`/entrainement${m ? `?module=${encodeURIComponent(m)}` : ""}`).then((s) => {
      setSerie(s);
      setAnswers({});
      setResult(null);
    });
  }, []);

  useEffect(() => draw(""), [draw]);

  const byId = Object.fromEntries((result?.results ?? []).map((r) => [r.id, r]));
  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <p className="label">Entraînement libre · sans XP</p>
      <h1 className="mt-1 text-2xl font-semibold">10 questions au hasard</h1>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <select
          className="field w-auto"
          value={module}
          aria-label="Module"
          onChange={(e) => {
            setModule(e.target.value);
            draw(e.target.value);
          }}
        >
          <option value="">Tous les modules</option>
          {serie?.modules.map((m) => (
            <option key={m} value={m}>
              {moduleLabel(m)}
            </option>
          ))}
        </select>
        <button type="button" className="btn-secondary" onClick={() => draw(module)}>
          Nouvelle série
        </button>
      </div>
      <ol className="mt-6 space-y-4">
        {serie?.questions.map((q, qi) => {
          const r = byId[q.id];
          return (
            <li key={q.id} className="panel p-4">
              <fieldset disabled={!!result}>
                <legend className="font-medium">
                  {qi + 1}. {q.enonce}
                </legend>
                <div className="mt-3 space-y-2">
                  {q.choix.map((c, ci) => {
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
                        {c}
                      </label>
                    );
                  })}
                </div>
              </fieldset>
              {r?.explication && <p className="mt-2 text-sm text-muted">{r.explication}</p>}
            </li>
          );
        })}
      </ol>
      {serie && !result && (
        <button
          type="button"
          className="btn-primary mt-6"
          disabled={Object.keys(answers).length === 0}
          onClick={() =>
            api<Result>("/entrainement/corriger", { method: "POST", body: { answers } }).then(setResult)
          }
        >
          Corriger
        </button>
      )}
      {result && <p className="mt-6 text-lg font-semibold">Score : {result.score} %</p>}
    </div>
  );
}

export default function EntrainementPage() {
  return (
    <RequireAuth>
      <Training />
    </RequireAuth>
  );
}
