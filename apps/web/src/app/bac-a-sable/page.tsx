"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { LabLoader } from "@/components/lab-loader";
import { LabsTabs } from "@/components/labs-tabs";
import { RequireAuth } from "@/components/require-auth";
import { api, ApiError, type LabSession, type Sandbox } from "@/lib/api";

const WARNING_MINUTES = 5; // avertissement avant l'arrêt de l'instance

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

/** « 12:05 » : temps restant avant l'arrêt de l'instance. */
function formatClock(seconds: number): string {
  const s = Math.max(0, seconds);
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

function SandboxPage() {
  const [info, setInfo] = useState<Sandbox | null>(null);
  const [busy, setBusy] = useState<"start" | "stop" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ended, setEnded] = useState(false); // l'instance suivie a disparu (durée écoulée ou inactivité)
  const [now, setNow] = useState(() => Date.now());

  const load = useCallback(async () => {
    try {
      const next = await api<Sandbox>("/bac-a-sable");
      setInfo((previous) => {
        if (previous?.session && !next.session) setEnded(true);
        return next;
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Impossible de charger l'instance libre.");
    }
  }, []);

  useEffect(() => {
    const first = setTimeout(load, 0);
    return () => clearTimeout(first);
  }, [load]);

  const session = info?.session ?? null;
  const status = session?.status ?? null;

  // Suivi : démarrage 2 s, file d'attente 5 s, ensuite toutes les 30 s pour voir l'arrêt ou la mise en veille.
  useEffect(() => {
    if (!status) return;
    const delay = status === "starting" ? 2000 : status === "queued" ? 5000 : 30000;
    const timer = setInterval(load, delay);
    return () => clearInterval(timer);
  }, [status, load]);

  // Compte à rebours à la seconde tant que l'instance existe ; à zéro, on se resynchronise avec le serveur.
  const counting = status === "running" || status === "sleeping";
  const deadline = session && counting ? new Date(session.expires_at).getTime() : null;
  useEffect(() => {
    if (deadline === null) return;
    const timer = setInterval(() => {
      const current = Date.now();
      setNow(current);
      if (current >= deadline) load();
    }, 1000);
    return () => clearInterval(timer);
  }, [deadline, load]);

  async function launch() {
    setBusy("start");
    setError(null);
    setEnded(false);
    try {
      const started = await api<LabSession>("/bac-a-sable/sessions", { method: "POST" });
      setInfo((current) => (current ? { ...current, session: started } : current));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Le lancement a échoué.");
    } finally {
      setBusy(null);
    }
  }

  async function stop() {
    if (!session) return;
    setBusy("stop");
    setError(null);
    try {
      await api(`/labs/sessions/${session.id}`, { method: "DELETE" });
      setInfo((current) => (current ? { ...current, session: null } : current));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "L'arrêt a échoué.");
    } finally {
      setBusy(null);
    }
  }

  if (!info) {
    return (
      <p className={`px-4 py-16 text-center text-sm ${error ? "text-bad" : "text-muted"}`}>{error ?? "Chargement…"}</p>
    );
  }

  const working = session?.status === "running" && session.url && session.consultant ? session : null;
  const remaining = deadline !== null ? Math.round((deadline - now) / 1000) : null;
  const warning = remaining !== null && remaining <= WARNING_MINUTES * 60;

  // Les instances vivent sous le domaine de la plateforme : ouverte sur une autre adresse, la connexion échoue.
  let correctHost: string | null = null;
  if (working?.url && typeof window !== "undefined") {
    const base = new URL(working.url).hostname.split(".labs.")[1];
    if (base && base !== window.location.hostname) {
      correctHost = `${window.location.protocol}//${base}${window.location.port ? `:${window.location.port}` : ""}/bac-a-sable`;
    }
  }

  return (
    <div className="flex min-h-[calc(100vh-57px)] flex-col lg:flex-row">
      <section className="flex min-h-0 min-w-0 flex-1 flex-col">
        {working ? (
          <>
            {warning && (
              <p role="alert" className="border-b border-bad/40 bg-bad/10 px-4 py-2 text-sm font-medium">
                Votre instance s&apos;arrête dans moins de {WARNING_MINUTES} minutes et rien ne sera conservé. Notez ce
                que vous voulez garder.
              </p>
            )}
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
              title="Instance Odoo libre"
              className="min-h-[70vh] w-full flex-1 border-0 bg-white"
            />
          </>
        ) : (
          <div className="mx-auto w-full max-w-2xl px-4 py-10">
            <LabsTabs className="mb-6" />
            <p className="label">Bac à sable · Odoo {info.odoo_version}</p>
            <h1 className="mt-1 text-2xl font-semibold sm:text-3xl">{info.titre}</h1>
            <p className="mt-3 text-muted">{info.description}</p>

            {ended && !session && (
              <p role="alert" className="mt-6 rounded-lg border border-accent/50 bg-accent/10 px-3 py-2 text-sm">
                Votre instance est terminée ({info.minutes} minutes écoulées, arrêt demandé ou 30 minutes sans
                activité). Relancez-en une neuve quand vous voulez.
              </p>
            )}

            {!session && info.autre_lab && (
              <p className="mt-6 text-sm text-muted">
                Vous avez déjà un lab en cours.{" "}
                <Link href={`/labs/${info.autre_lab}`} className="text-brand underline">
                  Le reprendre ou l&apos;arrêter
                </Link>{" "}
                avant de lancer l&apos;instance libre.
              </p>
            )}

            {!session && !info.autre_lab && (
              <button type="button" className="btn-primary mt-6" disabled={busy !== null} onClick={launch}>
                {busy === "start" ? "Lancement…" : `Lancer une instance (${info.minutes} min)`}
              </button>
            )}

            {status === "queued" && (
              <div className="mt-6 rounded-xl border border-brand/40 bg-brand/5 p-5" role="status" aria-live="polite">
                <p className="font-medium">Toutes les places sont occupées : vous êtes dans la file d&apos;attente.</p>
                <p className="mt-3 text-3xl font-semibold">
                  n° {session?.queue_position ?? "…"}
                  {session?.queue_size ? (
                    <span className="text-base font-normal text-muted"> sur {session.queue_size}</span>
                  ) : null}
                </p>
                <p className="mt-3 text-sm text-muted">
                  Votre instance démarre toute seule dès qu&apos;une place se libère. Laissez cette page ouverte.
                </p>
              </div>
            )}
            {status === "starting" && session && (
              <LabLoader phase={session.phase} since={new Date(session.created_at).getTime()} />
            )}
            {status === "sleeping" && (
              <div className="mt-6 rounded-xl border border-border bg-surface p-5" role="status" aria-live="polite">
                <p className="font-medium">Votre instance est en veille.</p>
                <p className="mt-2 text-sm text-muted">
                  Elle a été mise en pause faute d&apos;activité. Votre travail est conservé, mais le compte à rebours
                  continue : la reprise prend quelques secondes.
                </p>
                <button type="button" className="btn-primary mt-4" disabled={busy !== null} onClick={launch}>
                  {busy === "start" ? "Réveil…" : "Reprendre l'instance"}
                </button>
              </div>
            )}
            {session?.status === "failed" && <p className="mt-4 text-sm text-bad">{session.error}</p>}
          </div>
        )}
      </section>

      <aside className="w-full shrink-0 overflow-y-auto border-border bg-surface p-5 lg:w-[340px] lg:border-l">
        {/* Instance ouverte : l'iframe prend toute la place, les onglets passent dans le panneau. */}
        {working && <LabsTabs className="mb-4" />}
        <p className="label">Instance libre</p>
        {session && (
          <div className="mt-3 flex flex-wrap items-center gap-3">
            {remaining !== null && (
              <span
                role="timer"
                aria-label="Temps restant avant l'arrêt"
                className={`font-mono text-2xl font-semibold ${warning ? "text-bad" : ""}`}
              >
                {formatClock(remaining)}
              </span>
            )}
            <button type="button" className="btn-secondary" disabled={busy !== null} onClick={stop}>
              {busy === "stop" ? "Arrêt…" : status === "queued" ? "Quitter la file" : "Arrêter l'instance"}
            </button>
          </div>
        )}
        {working && (
          <a
            href={working.url ?? "#"}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-3 inline-block text-sm text-brand underline"
          >
            Ouvrir Odoo dans un onglet ↗
          </a>
        )}
        {working?.consultant && (
          <div className="mt-6 space-y-2">
            <p className="label">Accès administrateur</p>
            <CopyField label="Identifiant" value={working.consultant.login} />
            <CopyField label="Mot de passe" value={working.consultant.password} />
          </div>
        )}
        {error && (
          <p role="alert" className="mt-4 text-sm text-bad">
            {error}
          </p>
        )}
        <p className="label mt-6">Déjà installé</p>
        <ul className="mt-2 flex flex-wrap gap-2">
          {info.applications.map((app) => (
            <li key={app} className="rounded-full bg-brand/10 px-2.5 py-0.5 text-xs font-medium text-brand">
              {app}
            </li>
          ))}
        </ul>
        <p className="label mt-6">Règles</p>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted">
          <li>Vous êtes administrateur : installez d&apos;autres applications depuis le menu Applications.</li>
          <li>
            L&apos;instance s&apos;arrête {info.minutes} minutes après son démarrage, sans prolongation possible. Un
            avertissement s&apos;affiche {WARNING_MINUTES} minutes avant.
          </li>
          <li>Rien n&apos;est conservé : chaque lancement repart d&apos;une instance neuve.</li>
          <li>Pas de note ni d&apos;XP : entraînez-vous librement.</li>
          <li>Elle compte comme votre lab en cours : arrêtez-la pour démarrer un lab.</li>
          <li>Sans activité, elle se met en veille après 10 minutes et s&apos;arrête après 30 minutes.</li>
        </ul>
      </aside>
    </div>
  );
}

export default function BacASablePage() {
  return (
    <RequireAuth>
      <SandboxPage />
    </RequireAuth>
  );
}
