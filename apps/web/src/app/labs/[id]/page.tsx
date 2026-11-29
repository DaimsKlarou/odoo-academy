"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { LabLoader } from "@/components/lab-loader";
import { LabTerminal } from "@/components/lab-terminal";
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
  const [hints, setHints] = useState<{ indices: string[]; nb_indices: number; explication: string | null } | null>(null);
  const [now, setNow] = useState(() => Date.now());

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
        const found = await api<Lab>(`/labs/${id}`);
        if (!cancelled) setLab(found);
      } catch {
        if (!cancelled) setError("Impossible de charger ce lab.");
      }
      if (cancelled) return;
      // Préchargement : le lab se prépare pendant la lecture du ticket (204 si un autre lab est ouvert).
      try {
        const prepared = await api<LabSession | undefined>(`/labs/${id}/prepare`, { method: "POST" });
        if (!cancelled && prepared) setSession(prepared);
      } catch {
        // Le préchargement est un bonus : en cas d'échec, le bouton « Démarrer » fonctionne normalement.
      }
      if (!cancelled) await loadSession();
    })();
    return () => {
      cancelled = true;
    };
  }, [id, loadSession]);

  // Défi d'aventure : indices déjà achetés et explication une fois résolu.
  useEffect(() => {
    if (lab?.kind !== "aventure") return;
    api<{ indices: string[]; nb_indices: number; explication: string | null }>(`/aventure/defis/${id}`).then(setHints, () =>
      setHints(null),
    );
  }, [lab?.kind, id, check?.passed]);

  useEffect(() => {
    if (lab?.kind !== "aventure") return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [lab?.kind]);

  async function buyHint() {
    const r = await api<{ indices: string[]; nb_indices: number }>(`/aventure/defis/${id}/indice`, { method: "POST" });
    setHints((h) => ({ indices: r.indices, nb_indices: r.nb_indices, explication: h?.explication ?? null }));
  }

  // Pendant le démarrage : on interroge toutes les 3 s. Ensuite, une fois par minute (la page ouverte
  // compte comme une activité et évite l'arrêt automatique du lab).
  useEffect(() => {
    if (!session || session.lab_id !== id) return;
    const delay = session.status === "starting" ? 2000 : session.status === "running" ? 60000 : null;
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
  const otherLab = session && session.lab_id !== id && session.claimed ? session : null;
  const opened = mine?.claimed ? mine : null; // lab préparé en arrière-plan : pas encore « ouvert »
  const results = check?.results ?? mine?.last_attempt?.results ?? null;

  const adv = lab.aventure;
  const elapsed = opened ? Math.max(0, Math.floor((now - new Date(opened.created_at).getTime()) / 1000)) : 0;
  const working = opened?.status === "running" && opened.url && opened.consultant ? opened : null;

  // Les labs vivent sous le domaine de la plateforme (*.labs.<domaine>) : ouverte sur une autre adresse
  // (ex. localhost), la connexion d'Odoo dans le cadre échoue (« CSRF validation failed », cookies bloqués).
  let correctHost: string | null = null;
  if (working?.url && typeof window !== "undefined") {
    const labHost = new URL(working.url).hostname;
    const base = labHost.split(".labs.")[1];
    if (base && base !== window.location.hostname) {
      correctHost = `${window.location.protocol}//${base}${window.location.port ? `:${window.location.port}` : ""}${window.location.pathname}`;
    }
  }

  const startArea = (
    <div className="mt-6">
      {otherLab && (
        <p className="text-sm text-muted">
          Vous avez déjà un lab en cours.{" "}
          <Link href={`/labs/${otherLab.lab_id}`} className="text-brand underline">
            Le reprendre ou l&apos;arrêter
          </Link>{" "}
          avant d&apos;en démarrer un autre.
        </p>
      )}
      {!opened && !otherLab && (
        <>
          <p className="text-sm text-muted">
            Une instance Odoo {mine?.odoo_version ?? ""} dans l&apos;état du client est créée pour vous. Elle
            s&apos;arrête après 30 minutes sans activité.
          </p>
          <button type="button" className="btn-primary mt-4" disabled={busy !== null} onClick={() => run("start")}>
            {busy === "start" ? "Démarrage…" : "Démarrer le lab"}
          </button>
          {mine && !mine.claimed && (
            <p className="mt-2 text-xs text-muted" aria-live="polite">
              {mine.status === "running"
                ? "✓ Votre instance est déjà prête : l'accès sera immédiat."
                : "Votre instance se prépare en arrière-plan pendant que vous lisez le ticket."}
            </p>
          )}
        </>
      )}
      {opened?.status === "starting" && (
        <LabLoader phase={opened.phase} since={new Date(opened.created_at).getTime()} />
      )}
      {mine?.status === "failed" && <p className="mt-3 text-sm text-bad">{mine.error}</p>}
    </div>
  );

  return (
    <div className="flex min-h-[calc(100vh-57px)] flex-col">
      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        {/* Scène : l'Odoo du lab */}
        <section className="flex min-w-0 flex-1 flex-col">
          {working ? (
            <>
              <div className="flex items-center justify-between gap-3 border-b border-border bg-surface px-4 py-2 text-xs">
                <span className="font-mono text-muted">
                  Odoo {working.odoo_version} · {working.url?.replace(/^https?:\/\//, "")}
                </span>
                <a href={working.url ?? "#"} target="_blank" rel="noopener noreferrer" className="text-brand underline">
                  Ouvrir dans un onglet ↗
                </a>
              </div>
              {correctHost && (
                <p role="alert" className="border-b border-accent/50 bg-accent/10 px-4 py-2 text-sm">
                  La connexion à Odoo ne fonctionnera pas depuis cette adresse (cookies bloqués).{" "}
                  <a href={correctHost} className="font-semibold text-brand underline">
                    Ouvrir la plateforme sur la bonne adresse
                  </a>
                  .
                </p>
              )}
              <iframe
                src={working.url ?? undefined}
                title="Odoo du lab"
                className="min-h-[60vh] w-full flex-1 border-0 bg-white"
              />
            </>
          ) : (
            <div className="mx-auto w-full max-w-2xl px-4 py-10">
              <Link href={adv ? "/aventure" : "/labs"} className="text-sm text-muted hover:text-foreground">
                {adv ? "← La montagne" : "← Tous les labs"}
              </Link>
              <p className="label mt-4">
                {adv ? `Aventure · ville ${adv.ville}` : `${moduleLabel(lab.module)} · ${NIVEAUX[lab.niveau] ?? lab.niveau}`}
              </p>
              <h1 className="mt-1 text-2xl font-semibold sm:text-3xl">{lab.titre}</h1>
              <p className="mt-3 text-muted">
                Lisez le ticket et les objectifs : votre instance se prépare pendant ce temps.
              </p>
              {startArea}
            </div>
          )}
        </section>

        {/* Panneau de mission */}
        <aside className="w-full shrink-0 overflow-y-auto border-border bg-surface p-5 lg:w-[384px] lg:border-l">
          <p className="label">Mission{mine ? ` · Odoo ${mine.odoo_version}` : ""}</p>
          <h2 className="mt-1 text-lg font-semibold">{lab.titre}</h2>
          {adv ? (
            <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
              <span className="rounded-full bg-brand/10 px-2 py-0.5 font-semibold text-brand">{adv.points} pts</span>
              <span className="text-muted">
                {adv.problemes} problème{adv.problemes > 1 ? "s" : ""} à trouver · référence {adv.temps_reference_minutes} min
              </span>
            </div>
          ) : (
            <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
              <span className={`rounded-full px-2 py-0.5 font-semibold ${PRIORITY_STYLE[lab.ticket.priorite]}`}>
                {lab.ticket.priorite}
              </span>
              <span className="text-muted">SLA {lab.ticket.sla_minutes} min · {lab.xp} XP</span>
            </div>
          )}
          {adv && working && (
            <p className="mt-3 font-mono text-2xl">
              {String(Math.floor(elapsed / 60)).padStart(2, "0")}:{String(elapsed % 60).padStart(2, "0")}
              <span className="ml-2 text-xs text-muted">le temps compte dans le score</span>
            </p>
          )}
          <p className="mt-4 font-medium">
            {lab.ticket.client} <span className="font-normal text-muted">· {lab.ticket.commune}</span>
          </p>
          <p className="text-sm text-muted">{lab.ticket.interlocuteur}</p>
          <p className="mt-3 whitespace-pre-line text-sm leading-relaxed">{lab.ticket.message}</p>

          {!adv && (
            <>
              <p className="label mt-6">Objectifs</p>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted">
                {lab.objectifs.map((objectif) => (
                  <li key={objectif}>{objectif}</li>
                ))}
              </ul>
            </>
          )}
          {adv && (
            <section className="mt-6">
              <div className="flex items-center justify-between">
                <p className="label">Indices</p>
                {hints && hints.indices.length < hints.nb_indices && !hints.explication && (
                  <button type="button" className="btn-secondary text-xs" onClick={buyHint}>
                    💡 Un indice (−8 %)
                  </button>
                )}
              </div>
              {hints && hints.indices.length === 0 && (
                <p className="mt-2 text-xs text-muted">Aucun indice : score maximal. Explorez l&apos;Odoo ci-contre.</p>
              )}
              <ol className="mt-2 space-y-2">
                {hints?.indices.map((h, i) => (
                  <li key={i} className="rounded-xl border border-accent/50 bg-accent/10 p-3 text-sm">
                    💡 {h}
                  </li>
                ))}
              </ol>
            </section>
          )}

          {working?.consultant && (
            <div className="mt-6 space-y-2">
              <p className="label">Accès consultant</p>
              <CopyField label="Identifiant" value={working.consultant.login} />
              <CopyField label="Mot de passe" value={working.consultant.password} />
              <div className="flex flex-wrap gap-2 pt-2">
                <button type="button" className="btn-primary" disabled={busy !== null} onClick={() => run("check")}>
                  {busy === "check" ? "Vérification…" : adv ? "Valider mes corrections" : "Vérifier mon travail"}
                </button>
                <button type="button" className="btn-secondary" disabled={busy !== null} onClick={() => run("stop")}>
                  {busy === "stop" ? "Arrêt…" : "Arrêter"}
                </button>
              </div>
            </div>
          )}

          {error && (
            <p role="alert" className="mt-4 text-sm text-bad">
              {error}
            </p>
          )}

          {results && (
            <section className="mt-6">
              <p className="label">Vérification</p>
              {adv && check?.score !== null && check?.score !== undefined && (
                <p className="mt-2 rounded-xl bg-brand/10 px-3 py-2 text-sm font-medium">
                  {check.corriges} / {check.problemes} problème{(check.problemes ?? 0) > 1 ? "s" : ""} corrigé
                  {(check.corriges ?? 0) > 1 ? "s" : ""} · score {check.score} · record {check.meilleur}
                  {check.xp_awarded > 0 ? ` · +${check.xp_awarded} XP` : ""}
                </p>
              )}
              {adv && check?.passed && (
                <p className="mt-2 rounded-xl bg-ok/10 px-3 py-2 text-sm font-medium text-ok">
                  Tous les problèmes sont corrigés. Bravo !
                </p>
              )}
              {!adv && check?.passed && (
                <p className="mt-2 rounded-lg bg-ok/10 px-3 py-2 text-sm font-medium text-ok">
                  Ticket résolu{check.xp_awarded > 0 ? ` : +${check.xp_awarded} XP` : " (XP déjà obtenue pour ce lab)"}.
                </p>
              )}
              {adv && hints?.explication && (
                <p className="mt-3 whitespace-pre-line rounded-xl border border-border p-3 text-sm leading-relaxed">
                  {hints.explication}
                </p>
              )}
              <div className="mt-2">
                <Results results={results} />
              </div>
            </section>
          )}
        </aside>
      </div>

      {/* Terminal : journal du serveur Odoo du lab */}
      {working && <LabTerminal sessionId={working.id} />}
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
