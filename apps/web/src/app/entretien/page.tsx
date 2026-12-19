"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { ApiError, api } from "@/lib/api";

type Recruteur = { initiales: string; nom: string; poste: string; entreprise: string };
type Overview = {
  grade_actuel: { level: number; title: string };
  odoo_version: string;
  cible: {
    level: number;
    title: string;
    contenu_disponible: boolean;
    recruteur: Recruteur | null;
    conditions: { label: string; ok: boolean }[];
    versions: string[];
    version_ok: boolean;
    conditions_ok: boolean;
    cooldown_until: string | null;
    en_cours: string | null;
    dernier: { total: number; passed: boolean; finished_at: string } | null;
  } | null;
};
type Choice = { id: string; enonce: string; choix: string[] };
type Epreuve = "technique" | "pratique" | "situation" | "oral";
type Result = {
  total: number;
  passed: boolean;
  epreuves: { code: Epreuve; label: string; score: number; passee: boolean }[];
  a_revoir: { label: string; href: string }[];
  retry_at: string | null;
  certificat: string | null;
};
type State = {
  id: string;
  grade: number;
  titre: string;
  odoo_version: string;
  deadline: string;
  recruteur: Recruteur;
  terminees: Epreuve[];
  technique: Choice[];
  pratique: { lab: string; minutes: number; started_at: string | null; deadline: string | null };
  situation: { client: string; interlocuteur: string; ticket: string; questions: Choice[] };
  oral: { id: string; enonce: string }[];
  oral_max_chars: number;
  resultat: Result | null;
};

const STEPS: { code: Epreuve; label: string }[] = [
  { code: "technique", label: "Questions techniques" },
  { code: "pratique", label: "Exercice pratique" },
  { code: "situation", label: "Mise en situation" },
  { code: "oral", label: "Échange avec le recruteur" },
];

function formatDate(value: string) {
  return new Date(value).toLocaleString("fr-FR", { dateStyle: "long", timeStyle: "short" });
}

function Countdown({ deadline, onEnd }: { deadline: string; onEnd?: () => void }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => {
      const current = Date.now();
      setNow(current);
      if (current >= new Date(deadline).getTime()) {
        clearInterval(timer);
        onEnd?.();
      }
    }, 1000);
    return () => clearInterval(timer);
  }, [deadline, onEnd]);
  const seconds = Math.max(0, Math.floor((new Date(deadline).getTime() - now) / 1000));
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  return (
    <span className={`font-mono ${seconds < 300 ? "text-bad" : ""}`} aria-live="off">
      {h > 0 ? `${h}:` : ""}
      {String(m).padStart(h > 0 ? 2 : 1, "0")}:{String(seconds % 60).padStart(2, "0")}
    </span>
  );
}

function RecruteurCard({ recruteur }: { recruteur: Recruteur }) {
  return (
    <div className="flex items-center gap-3">
      <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-brand/10 font-mono text-brand">
        {recruteur.initiales}
      </span>
      <span className="text-sm">
        <span className="block font-medium">{recruteur.nom}</span>
        <span className="block text-muted">
          {recruteur.poste} · {recruteur.entreprise}
        </span>
      </span>
    </div>
  );
}

function ChoiceForm({
  questions,
  onSubmit,
  busy,
}: {
  questions: Choice[];
  onSubmit: (answers: Record<string, number>) => void;
  busy: boolean;
}) {
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const complete = questions.every((q) => answers[q.id] !== undefined);
  return (
    <>
      <ol className="mt-4 space-y-4">
        {questions.map((q, qi) => (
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
      <button type="button" className="btn-primary mt-6" disabled={!complete || busy} onClick={() => onSubmit(answers)}>
        {busy ? "Envoi…" : "Valider cette épreuve"}
      </button>
      {!complete && <p className="mt-2 text-xs text-muted">Répondez à toutes les questions pour valider.</p>}
    </>
  );
}

function Practical({ state, call, busy }: { state: State; call: (path: string) => void; busy: boolean }) {
  const { pratique } = state;
  if (!pratique.started_at || !pratique.deadline) {
    return (
      <div className="panel mt-4 p-5 text-sm">
        <p>
          Vous avez <strong>{pratique.minutes} minutes</strong> pour résoudre le ticket du lab sur une instance
          Odoo <strong>neuve</strong>. Seul un lab démarré après le début de l&apos;épreuve compte : si un lab est
          déjà ouvert, arrêtez-le d&apos;abord.
        </p>
        <button type="button" className="btn-primary mt-4" disabled={busy} onClick={() => call("pratique/demarrer")}>
          Démarrer l&apos;épreuve pratique
        </button>
      </div>
    );
  }
  return (
    <div className="panel mt-4 p-5 text-sm">
      <p className="text-lg">
        Temps restant : <Countdown deadline={pratique.deadline} />
      </p>
      <ol className="mt-3 list-decimal space-y-1 pl-5">
        <li>Ouvrez le lab dans un nouvel onglet et démarrez une instance.</li>
        <li>Résolvez le ticket, puis cliquez sur « Vérifier » dans le lab.</li>
        <li>Revenez ici et validez l&apos;épreuve : la meilleure vérification faite à temps est retenue.</li>
      </ol>
      <div className="mt-4 flex flex-wrap gap-3">
        <a href={`/labs/${pratique.lab}`} target="_blank" rel="noopener" className="btn-secondary">
          Ouvrir le lab ↗
        </a>
        <button type="button" className="btn-primary" disabled={busy} onClick={() => call("pratique")}>
          Valider l&apos;épreuve pratique
        </button>
      </div>
    </div>
  );
}

function Oral({
  state,
  onSubmit,
  busy,
}: {
  state: State;
  onSubmit: (reponses: Record<string, string>) => void;
  busy: boolean;
}) {
  const [reponses, setReponses] = useState<Record<string, string>>({});
  return (
    <div className="mt-4 space-y-4">
      <RecruteurCard recruteur={state.recruteur} />
      {state.oral.map((q, qi) => (
        <div key={q.id} className="panel p-4">
          <label htmlFor={`oral-${q.id}`} className="font-medium">
            {qi + 1}. {q.enonce}
          </label>
          <textarea
            id={`oral-${q.id}`}
            className="field mt-2 min-h-28"
            maxLength={state.oral_max_chars}
            value={reponses[q.id] ?? ""}
            onChange={(e) => setReponses((r) => ({ ...r, [q.id]: e.target.value }))}
          />
        </div>
      ))}
      <p className="text-xs text-muted">
        Répondez comme à un vrai recruteur : expliquez ce que vous faites et pourquoi, avec les termes d&apos;Odoo.
      </p>
      <button type="button" className="btn-primary" disabled={busy} onClick={() => onSubmit(reponses)}>
        {busy ? "Envoi…" : "Valider l'échange"}
      </button>
    </div>
  );
}

function ResultView({ state }: { state: State }) {
  const result = state.resultat!;
  return (
    <div className={`panel mt-6 border-l-4 p-6 ${result.passed ? "border-l-ok" : "border-l-bad"}`}>
      <h2 className="text-2xl font-semibold">
        {result.passed ? `Bienvenue, ${state.titre} !` : "Pas cette fois"} · {result.total} / 100
      </h2>
      <p className="mt-1 text-sm text-muted">Réussite : 70 de moyenne et au moins 50 à chaque épreuve.</p>
      <ul className="mt-4 space-y-2">
        {result.epreuves.map((e) => (
          <li key={e.code} className="flex items-center justify-between gap-3 text-sm">
            <span>{e.label}</span>
            <span className={`font-mono ${e.score >= 50 ? "text-ok" : "text-bad"}`}>
              {e.passee ? `${e.score} / 100` : "non passée (0)"}
            </span>
          </li>
        ))}
      </ul>
      {result.passed && result.certificat && (
        <Link href={`/certificats/${result.certificat}`} className="btn-primary mt-5">
          Voir mon certificat
        </Link>
      )}
      {!result.passed && (
        <>
          {result.a_revoir.length > 0 && (
            <>
              <p className="mt-5 font-medium">À revoir avant la prochaine tentative</p>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
                {result.a_revoir.map((item) => (
                  <li key={item.href}>
                    <Link href={item.href} className="text-brand underline">
                      {item.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </>
          )}
          {result.retry_at && (
            <p className="mt-4 text-sm text-muted">Nouvelle tentative possible à partir du {formatDate(result.retry_at)}.</p>
          )}
        </>
      )}
    </div>
  );
}

function Interview() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [state, setState] = useState<State | null>(null);
  const [step, setStep] = useState<Epreuve | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const failed = (e: unknown) => setError(e instanceof ApiError ? e.message : "Chargement impossible.");
    api<Overview>("/entretiens").then((data) => {
      // Entretien en cours : on charge ses épreuves avant d'afficher la page.
      if (!data.cible?.en_cours) return setOverview(data);
      api<State>(`/entretiens/${data.cible.en_cours}`).then((current) => {
        setState(current);
        setOverview(data);
      }, failed);
    }, failed);
  }, []);

  async function run(request: () => Promise<State>) {
    setBusy(true);
    setError(null);
    try {
      const next = await request();
      setState(next);
      setStep(null);
      window.scrollTo({ top: 0 });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "La demande a échoué.");
    } finally {
      setBusy(false);
    }
  }

  const post = (path: string, body?: unknown) =>
    run(() => api<State>(`/entretiens/${state!.id}/${path}`, { method: "POST", body }));

  const reload = useCallback(() => {
    if (state) void api<State>(`/entretiens/${state.id}`).then(setState);
  }, [state]);

  if (!overview) return <p className="mx-auto max-w-3xl px-4 py-8 text-sm text-muted">{error ?? "Chargement…"}</p>;

  const cible = overview.cible;

  // Entretien en cours ou terminé.
  if (state) {
    if (state.resultat) {
      return (
        <div className="mx-auto max-w-3xl px-4 py-8">
          <p className="label">Entretien · {state.titre} · Odoo {state.odoo_version}</p>
          <ResultView state={state} />
        </div>
      );
    }
    const current = step ?? STEPS.find((s) => !state.terminees.includes(s.code))!.code;
    return (
      <div className="mx-auto max-w-3xl px-4 py-8">
        <div className="sticky top-0 z-10 -mx-4 flex items-center justify-between border-b border-border bg-background/95 px-4 py-3">
          <p className="label">
            Entretien · {state.titre} · Odoo {state.odoo_version}
          </p>
          <p className="text-lg">
            <Countdown deadline={state.deadline} onEnd={reload} />
          </p>
        </div>
        <ol className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
          {STEPS.map((s, i) => {
            const done = state.terminees.includes(s.code);
            return (
              <li key={s.code}>
                <button
                  type="button"
                  disabled={done}
                  onClick={() => setStep(s.code)}
                  className={`w-full rounded-lg border p-2 text-left text-xs ${
                    current === s.code ? "border-brand bg-brand/10" : "border-border"
                  } ${done ? "opacity-60" : "hover:border-brand"}`}
                >
                  <span className="block font-mono">{done ? "✓" : i + 1}</span>
                  {s.label}
                </button>
              </li>
            );
          })}
        </ol>

        {error && <p className="mt-4 text-sm text-bad">{error}</p>}

        {current === "technique" && (
          <section className="mt-6">
            <h2 className="text-lg font-semibold">Questions techniques</h2>
            <ChoiceForm
              key="technique"
              questions={state.technique}
              busy={busy}
              onSubmit={(answers) => post("epreuves/technique", { answers })}
            />
          </section>
        )}
        {current === "pratique" && (
          <section className="mt-6">
            <h2 className="text-lg font-semibold">Exercice pratique dans un lab</h2>
            <Practical state={state} busy={busy} call={(path) => post(path)} />
          </section>
        )}
        {current === "situation" && (
          <section className="mt-6">
            <h2 className="text-lg font-semibold">Mise en situation client</h2>
            <div className="panel mt-4 p-5">
              <p className="label">
                {state.situation.client} · {state.situation.interlocuteur}
              </p>
              <p className="mt-3 whitespace-pre-line text-sm leading-relaxed">{state.situation.ticket}</p>
            </div>
            <ChoiceForm
              key="situation"
              questions={state.situation.questions}
              busy={busy}
              onSubmit={(answers) => post("epreuves/situation", { answers })}
            />
          </section>
        )}
        {current === "oral" && (
          <section className="mt-6">
            <h2 className="text-lg font-semibold">Échange avec le recruteur</h2>
            <Oral state={state} busy={busy} onSubmit={(reponses) => post("oral", { reponses })} />
          </section>
        )}

        <div className="mt-10 border-t border-border pt-4">
          <button
            type="button"
            className="text-sm text-muted underline hover:text-foreground"
            disabled={busy}
            onClick={() => {
              if (window.confirm("Terminer maintenant ? Les épreuves non passées vaudront 0.")) void post("terminer");
            }}
          >
            Terminer l&apos;entretien maintenant
          </button>
        </div>
      </div>
    );
  }

  // Pas d'entretien en cours : présentation et conditions.
  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <p className="label">Entretien d&apos;embauche · Odoo {overview.odoo_version}</p>
      {!cible ? (
        <h1 className="mt-1 text-2xl font-semibold">Vous avez atteint le grade le plus élevé.</h1>
      ) : (
        <>
          <h1 className="mt-1 text-2xl font-semibold sm:text-3xl">Devenir {cible.title}</h1>
          <p className="mt-2 text-muted">Grade actuel : {overview.grade_actuel.title}</p>
          {!cible.contenu_disponible ? (
            <p className="panel mt-6 p-5 text-sm">L&apos;entretien de ce grade arrive bientôt.</p>
          ) : (
            <div className="panel mt-6 p-5">
              {cible.recruteur && <RecruteurCard recruteur={cible.recruteur} />}
              <ul className="mt-4 list-disc space-y-1 pl-5 text-sm">
                <li>4 épreuves : questions techniques, exercice pratique dans un lab, mise en situation client, échange.</li>
                <li>2 heures au total, dont 30 minutes pour l&apos;exercice pratique.</li>
                <li>Réussite : 70 de moyenne et au moins 50 à chaque épreuve. En cas d&apos;échec : 48 h d&apos;attente.</li>
                <li>Réussi : nouveau grade, 500 XP et un certificat vérifiable.</li>
              </ul>
              {!cible.version_ok && (
                <p className="mt-4 rounded-lg border border-accent/40 bg-accent/10 p-3 text-sm">
                  Cet entretien se passe en Odoo {cible.versions.join(", ")} : son exercice pratique n&apos;existe pas
                  en Odoo {overview.odoo_version}. Vous pouvez changer de version en refaisant le questionnaire
                  d&apos;orientation.
                </p>
              )}
              <p className="mt-5 font-medium">Conditions d&apos;accès</p>
              <ul className="mt-2 space-y-1 text-sm">
                {cible.conditions.map((c) => (
                  <li key={c.label} className={c.ok ? "text-ok" : "text-muted"}>
                    {c.ok ? "✓" : "○"} {c.label}
                  </li>
                ))}
              </ul>
              {cible.dernier && !cible.dernier.passed && (
                <p className="mt-4 text-sm text-muted">
                  Dernière tentative : {cible.dernier.total} / 100, le {formatDate(cible.dernier.finished_at)}.
                </p>
              )}
              {cible.cooldown_until && (
                <p className="mt-2 text-sm text-bad">Prochaine tentative à partir du {formatDate(cible.cooldown_until)}.</p>
              )}
              {error && <p className="mt-4 text-sm text-bad">{error}</p>}
              <div className="mt-5 flex flex-wrap gap-3">
                <button
                  type="button"
                  className="btn-primary"
                  disabled={!cible.conditions_ok || !!cible.cooldown_until || busy}
                  onClick={() =>
                    run(() => api<State>(`/entretiens/${cible.level}`, { method: "POST" }))
                  }
                >
                  Commencer l&apos;entretien
                </button>
                {!cible.conditions_ok && (
                  <Link href="/academie" className="btn-secondary">
                    Préparer les conditions
                  </Link>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}

export default function EntretienPage() {
  return (
    <RequireAuth>
      <Interview />
    </RequireAuth>
  );
}
