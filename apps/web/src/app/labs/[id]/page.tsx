"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api, ApiError, type CheckResponse, type CheckResult, type Lab, type LabSession } from "@/lib/api";
import { moduleLabel, NIVEAUX } from "@/lib/modules";

const PRIORITY_STYLE: Record<string, string> = {
  P1: "bg-red-500/15 text-red-700 dark:text-red-300",
  P2: "bg-accent/25 text-foreground",
  P3: "bg-brand/10 text-brand",
};

function CopyField({ label, value }: { label: string; value: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="flex items-center justify-between gap-3 rounded-md bg-background px-3 py-2">
      <span className="text-sm">
        <span className="text-muted">{label} : </span>
        <code className="font-mono">{value}</code>
      </span>
      <button
        type="button"
        className="text-xs font-medium text-brand"
        onClick={async () => {
          await navigator.clipboard.writeText(value);
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        }}
      >
        {copied ? "Copié" : "Copier"}
      </button>
    </div>
  );
}

function Results({ results }: { results: CheckResult[] }) {
  return (
    <ul className="space-y-2">
      {results.map((result) => (
        <li key={result.code} className="flex gap-3 rounded-md border border-border p-3">
          <span
            aria-label={result.passed ? "Réussi" : "Non réussi"}
            className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
              result.passed ? "bg-green-600 text-white" : "bg-red-500/15 text-red-700 dark:text-red-300"
            }`}
          >
            {result.passed ? "✓" : "✗"}
          </span>
          <span>
            <span className="block text-sm font-medium">{result.label}</span>
            <span className="block text-sm text-muted">{result.detail}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

function LabDetail({ id }: { id: string }) {
  const [lab, setLab] = useState<Lab | null>(null);
  const [session, setSession] = useState<LabSession | null>(null);
  const [check, setCheck] = useState<CheckResponse | null>(null);
  const [busy, setBusy] = useState<"start" | "check" | "stop" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadSession = useCallback(async () => {
    try {
      setSession(await api<LabSession>("/labs/sessions/current"));
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) setSession(null);
      else setError("Impossible de vérifier l'état du lab.");
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const labs = await api<Lab[]>("/labs");
        if (!cancelled) setLab(labs.find((item) => item.id === id) ?? null);
      } catch {
        if (!cancelled) setError("Impossible de charger ce lab.");
      }
      if (!cancelled) await loadSession();
    })();
    return () => {
      cancelled = true;
    };
  }, [id, loadSession]);

  // Pendant le démarrage : on interroge toutes les 3 s. Ensuite, une fois par minute (la page ouverte
  // compte comme une activité et évite l'arrêt automatique du lab).
  useEffect(() => {
    if (!session || session.lab_id !== id) return;
    const delay = session.status === "starting" ? 3000 : session.status === "running" ? 60000 : null;
    if (delay === null) return;
    const timer = setInterval(loadSession, delay);
    return () => clearInterval(timer);
  }, [session, id, loadSession]);

  async function run(action: "start" | "check" | "stop") {
    setBusy(action);
    setError(null);
    try {
      if (action === "start") {
        setCheck(null);
        setSession(await api<LabSession>(`/labs/${id}/sessions`, { method: "POST" }));
      } else if (action === "check" && session) {
        setCheck(await api<CheckResponse>(`/labs/sessions/${session.id}/check`, { method: "POST" }));
        await loadSession();
      } else if (action === "stop" && session) {
        await api(`/labs/sessions/${session.id}`, { method: "DELETE" });
        setSession(null);
        setCheck(null);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "L'action a échoué.");
    } finally {
      setBusy(null);
    }
  }

  if (error && !lab) return <p className="px-4 py-16 text-center text-sm text-red-700">{error}</p>;
  if (!lab) return <p className="px-4 py-16 text-center text-sm text-muted">Chargement…</p>;

  const mine = session && session.lab_id === id ? session : null;
  const otherLab = session && session.lab_id !== id ? session : null;
  const results = check?.results ?? mine?.last_attempt?.results ?? null;

  return (
    <div className="mx-auto max-w-3xl px-4 py-10">
      <Link href="/labs" className="text-sm text-muted hover:text-foreground">
        ← Tous les labs
      </Link>
      <p className="mt-4 text-sm font-medium text-brand">
        {moduleLabel(lab.module)} · {NIVEAUX[lab.niveau] ?? lab.niveau}
      </p>
      <h1 className="mt-1 text-2xl font-semibold sm:text-3xl">{lab.titre}</h1>

      <article className="mt-6 rounded-xl border border-border bg-surface p-5">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className={`rounded-full px-2 py-0.5 font-semibold ${PRIORITY_STYLE[lab.ticket.priorite]}`}>
            {lab.ticket.priorite}
          </span>
          <span className="text-muted">SLA {lab.ticket.sla_minutes} min</span>
          <span className="text-muted">· {lab.xp} XP</span>
        </div>
        <p className="mt-3 font-medium">
          {lab.ticket.client} <span className="font-normal text-muted">· {lab.ticket.commune}</span>
        </p>
        <p className="text-sm text-muted">{lab.ticket.interlocuteur}</p>
        <p className="mt-4 whitespace-pre-line text-sm leading-relaxed">{lab.ticket.message}</p>
      </article>

      <section className="mt-6">
        <h2 className="font-semibold">Objectifs</h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted">
          {lab.objectifs.map((objectif) => (
            <li key={objectif}>{objectif}</li>
          ))}
        </ul>
      </section>

      <section className="mt-8 rounded-xl border border-border bg-surface p-5">
        <h2 className="font-semibold">Votre instance Odoo</h2>

        {otherLab && (
          <p className="mt-3 text-sm text-muted">
            Vous avez déjà un lab en cours.{" "}
            <Link href={`/labs/${otherLab.lab_id}`} className="text-brand underline">
              Le reprendre ou l&apos;arrêter
            </Link>{" "}
            avant d&apos;en démarrer un autre.
          </p>
        )}

        {!mine && !otherLab && (
          <div className="mt-3">
            <p className="text-sm text-muted">
              Une instance Odoo 19 dans l&apos;état du client est créée pour vous. Elle s&apos;arrête après 30 minutes
              sans activité.
            </p>
            <button type="button" className="btn-primary mt-4" disabled={busy !== null} onClick={() => run("start")}>
              {busy === "start" ? "Démarrage…" : "Démarrer le lab"}
            </button>
          </div>
        )}

        {mine?.status === "starting" && (
          <p className="mt-3 text-sm text-muted" aria-live="polite">
            Préparation de votre instance Odoo… (environ 30 secondes)
          </p>
        )}

        {mine?.status === "failed" && <p className="mt-3 text-sm text-red-700">{mine.error}</p>}

        {mine?.status === "running" && mine.url && mine.consultant && (
          <div className="mt-4 space-y-4">
            <div className="space-y-2">
              <CopyField label="Identifiant" value={mine.consultant.login} />
              <CopyField label="Mot de passe" value={mine.consultant.password} />
            </div>
            <div className="flex flex-wrap gap-3">
              <a href={mine.url} target="_blank" rel="noopener noreferrer" className="btn-primary">
                Ouvrir mon Odoo ↗
              </a>
              <button type="button" className="btn-secondary" disabled={busy !== null} onClick={() => run("check")}>
                {busy === "check" ? "Vérification…" : "Vérifier mon travail"}
              </button>
              <button type="button" className="btn-secondary" disabled={busy !== null} onClick={() => run("stop")}>
                {busy === "stop" ? "Arrêt…" : "Arrêter le lab"}
              </button>
            </div>
          </div>
        )}

        {error && (
          <p role="alert" className="mt-4 text-sm text-red-700 dark:text-red-300">
            {error}
          </p>
        )}
      </section>

      {results && (
        <section className="mt-8">
          <h2 className="font-semibold">Résultat de la vérification</h2>
          {check?.passed && (
            <p className="mt-3 rounded-md bg-green-600/10 px-3 py-2 text-sm font-medium text-green-800 dark:text-green-300">
              Ticket résolu{check.xp_awarded > 0 ? ` : +${check.xp_awarded} XP` : " (XP déjà obtenue pour ce lab)"}.
            </p>
          )}
          <div className="mt-3">
            <Results results={results} />
          </div>
        </section>
      )}
    </div>
  );
}

export default function LabPage() {
  const params = useParams<{ id: string }>();
  return (
    <RequireAuth>
      <LabDetail id={params.id} />
    </RequireAuth>
  );
}
