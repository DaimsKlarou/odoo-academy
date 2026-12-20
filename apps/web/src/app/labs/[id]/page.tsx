"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useEffectEvent, useRef, useState } from "react";
import { LabLoader } from "@/components/lab-loader";
import { LabTerminal } from "@/components/lab-terminal";
import { LabWorkspace } from "@/components/lab-workspace";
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

/** « d'ici 12 minutes » / « dans la minute » : délai avant la suppression d'un lab en veille. */
function sleepDeadline(deadline: string, now: number): string {
  const minutes = Math.ceil((new Date(deadline).getTime() - now) / 60000);
  return minutes <= 1 ? "dans la minute" : `d'ici ${minutes} minutes`;
}

/** Message affiché quand le lab suivi n'existe plus côté serveur (selon son dernier état connu). */
function lostMessage(status: LabSession["status"]): string {
  if (status === "queued") {
    return "Aucune place ne s'est libérée à temps : votre demande a expiré. Relancez le lab dans quelques minutes.";
  }
  if (status === "starting") return "Le démarrage de votre lab n'a pas abouti. Relancez-le.";
  return "Votre lab a été supprimé (30 minutes sans activité ou durée maximale atteinte). Relancez-le pour repartir d'une instance neuve.";
}

function LabDetail({ id }: { id: string }) {
  const [lab, setLab] = useState<Lab | null>(null);
  const [session, setSession] = useState<LabSession | null>(null);
  const [check, setCheck] = useState<CheckResponse | null>(null);
  const [busy, setBusy] = useState<"start" | "resume" | "check" | "stop" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [locked, setLocked] = useState<string | null>(null); // lab verrouillé : cours non terminé, test de niveau non réussi
  const [notice, setNotice] = useState<string | null>(null); // pourquoi le lab a disparu (attente expirée, suppression)
  const lastSession = useRef<LabSession | null>(null);
  const [hints, setHints] = useState<{ indices: string[]; nb_indices: number; explication: string | null } | null>(null);
  const [now, setNow] = useState(() => Date.now());
  // Labs de développement : onglet « Code » (par défaut) ou « Odoo ». Les deux restent montés pour ne rien perdre.
  const [tab, setTab] = useState<"odoo" | "code">("code");
  const [frameKey, setFrameKey] = useState(0); // change après « Appliquer » : le cadre Odoo se recharge
  const [applying, setApplying] = useState(false);
  // Lien « Résoudre dans son instance » de la carte de l'Aventure (?demarrer=1) : démarrage direct, une seule fois.
  const autoStart = useRef<"attente" | "demande" | "fait">("attente");
  const [sessionChecked, setSessionChecked] = useState(false);

  useEffect(() => {
    lastSession.current = session;
  }, [session]);

  const loadSession = useCallback(async () => {
    try {
      setSession(await api<LabSession>("/labs/sessions/current"));
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        // L'API ne renvoie plus la session une fois échouée ou supprimée : on explique pourquoi elle a disparu.
        const lost = lastSession.current;
        if (lost?.claimed) setNotice(lostMessage(lost.status));
        setSession(null);
      } else setError("Impossible de vérifier l'état du lab.");
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const found = await api<Lab>(`/labs/${id}`);
        if (!cancelled) setLab(found);
      } catch (err) {
        if (cancelled) return;
        // 403 : le cours du module n'est pas terminé. Rien à précharger, on renvoie vers les cours.
        if (err instanceof ApiError && err.status === 403) setLocked(err.message);
        else setError("Impossible de charger ce lab.");
        return;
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
      if (!cancelled) setSessionChecked(true);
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

  // Horloge : chronomètre du défi d'aventure (1 s), compte à rebours d'un lab en veille (15 s suffisent).
  const sleeping = session?.status === "sleeping";
  useEffect(() => {
    const adventure = lab?.kind === "aventure";
    if (!adventure && !sleeping) return;
    const tick = () => setNow(Date.now());
    const first = setTimeout(tick, 0); // l'horloge a pu rester figée pendant que le lab tournait
    const timer = setInterval(tick, adventure ? 1000 : 15000);
    return () => {
      clearTimeout(first);
      clearInterval(timer);
    };
  }, [lab?.kind, sleeping]);

  async function buyHint() {
    const r = await api<{ indices: string[]; nb_indices: number }>(`/aventure/defis/${id}/indice`, { method: "POST" });
    setHints((h) => ({ indices: r.indices, nb_indices: r.nb_indices, explication: h?.explication ?? null }));
  }

  // Rythme d'interrogation : démarrage 2 s ; file d'attente 5 s (le rang évolue lentement, et chaque appel fait
  // avancer la file côté serveur) ; ensuite une fois par minute pour voir passer le lab en veille ou supprimé.
  // Consulter la page ne maintient PAS le lab en vie : seul le trafic réel d'Odoo compte.
  useEffect(() => {
    if (!session || session.lab_id !== id) return;
    const delays: Partial<Record<LabSession["status"], number>> = {
      starting: 2000,
      queued: 5000,
      running: 60000,
      sleeping: 60000,
    };
    const delay = delays[session.status] ?? null;
    if (delay === null) return;
    const timer = setInterval(loadSession, delay);
    return () => clearInterval(timer);
  }, [session, id, loadSession]);

  async function run(action: "start" | "resume" | "check" | "stop") {
    setBusy(action);
    setError(null);
    try {
      if (action === "start") {
        setCheck(null);
        setNotice(null);
        setSession(await api<LabSession>(`/labs/${id}/sessions`, { method: "POST" }));
      } else if (action === "resume" && session) {
        setNotice(null);
        try {
          setSession(await api<LabSession>(`/labs/sessions/${session.id}/resume`, { method: "POST" }));
        } catch (err) {
          await loadSession(); // 409 : le lab n'est plus en veille (déjà repris ou supprimé) : on se resynchronise
          throw err;
        }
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

  const startFromLink = useEffectEvent(() => run("start"));

  // ?demarrer=1 : une fois l'état connu, on démarre l'instance sauf si ce lab est déjà ouvert ou qu'un autre lab
  // est en cours (la page l'explique alors). Le paramètre est retiré : un rafraîchissement ne relance rien.
  useEffect(() => {
    if (autoStart.current === "attente") {
      const params = new URLSearchParams(window.location.search);
      if (params.get("demarrer") !== "1") {
        autoStart.current = "fait";
        return;
      }
      autoStart.current = "demande";
      params.delete("demarrer");
      const query = params.toString();
      window.history.replaceState(null, "", `${window.location.pathname}${query ? `?${query}` : ""}`);
    }
    if (autoStart.current !== "demande" || !sessionChecked || !lab) return;
    if (session?.claimed) {
      autoStart.current = "fait";
      return;
    }
    const timer = setTimeout(() => {
      autoStart.current = "fait";
      startFromLink();
    }, 0);
    return () => clearTimeout(timer);
  }, [sessionChecked, lab, session]);

  if (locked) {
    return (
      <div className="mx-auto max-w-lg px-4 py-16 text-center">
        <h1 className="text-xl font-semibold">Ce lab est verrouillé</h1>
        <p className="mt-3 text-sm text-muted">{locked}</p>
        <p className="mt-1 text-sm text-muted">
          Terminez les leçons du module et leurs exercices, ou réussissez son test de niveau.
        </p>
        <Link href="/academie" className="btn-primary mt-6 inline-block">
          Aller aux cours
        </Link>
      </div>
    );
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
          {notice && (
            <p role="alert" className="mb-4 rounded-lg border border-accent/50 bg-accent/10 px-3 py-2 text-sm">
              {notice}
            </p>
          )}
          <p className="text-sm text-muted">
            Une instance Odoo {mine?.odoo_version ?? ""} dans l&apos;état du client est créée pour vous. Sans activité,
            elle se met en veille après 10 minutes (votre travail est conservé) et elle est supprimée après
            30 minutes.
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
      {opened?.status === "queued" && (
        <div className="mt-4 rounded-xl border border-brand/40 bg-brand/5 p-5" role="status" aria-live="polite">
          <p className="font-medium">Tous les labs sont occupés : vous êtes dans la file d&apos;attente.</p>
          <p className="mt-3 text-3xl font-semibold">
            n° {opened.queue_position ?? "…"}
            {opened.queue_size ? <span className="text-base font-normal text-muted"> sur {opened.queue_size}</span> : null}
          </p>
          <p className="mt-3 text-sm text-muted">
            Votre lab démarre automatiquement dès qu&apos;une place se libère (attente maximale : 15 minutes). Laissez
            cette page ouverte : votre rang se met à jour tout seul.
          </p>
          <button type="button" className="btn-secondary mt-4" disabled={busy !== null} onClick={() => run("stop")}>
            {busy === "stop" ? "Annulation…" : "Quitter la file"}
          </button>
        </div>
      )}
      {opened?.status === "starting" && (
        <LabLoader phase={opened.phase} since={new Date(opened.created_at).getTime()} />
      )}
      {opened?.status === "sleeping" && (
        <div className="mt-4 rounded-xl border border-border bg-surface p-5" role="status" aria-live="polite">
          <p className="font-medium">Votre lab est en veille.</p>
          <p className="mt-2 text-sm text-muted">
            Il a été mis en pause faute d&apos;activité, pour libérer de la place : votre travail est conservé et la
            reprise prend quelques secondes.
            {opened.idle_deadline
              ? ` Sans reprise ${sleepDeadline(opened.idle_deadline, now)}, il sera supprimé.`
              : ""}
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            <button type="button" className="btn-primary" disabled={busy !== null} onClick={() => run("resume")}>
              {busy === "resume" ? "Réveil…" : "Reprendre le lab"}
            </button>
            <button type="button" className="btn-secondary" disabled={busy !== null} onClick={() => run("stop")}>
              {busy === "stop" ? "Arrêt…" : "Arrêter"}
            </button>
          </div>
        </div>
      )}
      {mine?.status === "failed" && <p className="mt-3 text-sm text-bad">{mine.error}</p>}
    </div>
  );

  return (
    // Labs de code, grand écran : poste de travail à la hauteur de la fenêtre (éditeur et bouton « Appliquer »
    // toujours visibles, le ticket défile à part). Ailleurs, la page défile normalement.
    <div
      className={`flex min-h-[calc(100vh-57px)] flex-col ${working && lab.workspace ? "lg:h-[calc(100vh-57px)]" : ""}`}
    >
      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        {/* Scène : l'Odoo du lab */}
        <section className="flex min-h-0 min-w-0 flex-1 flex-col">
          {working ? (
            <>
              <div className="flex items-center justify-between gap-3 border-b border-border bg-surface px-4 py-2 text-xs">
                {lab.workspace ? (
                  <div role="tablist" aria-label="Poste de travail" className="flex gap-1">
                    {(["code", "odoo"] as const).map((name) => (
                      <button
                        key={name}
                        type="button"
                        role="tab"
                        aria-selected={tab === name}
                        onClick={() => setTab(name)}
                        className={`rounded-md px-3 py-1 font-medium ${
                          tab === name ? "bg-brand/15 text-foreground" : "text-muted hover:text-foreground"
                        }`}
                      >
                        {name === "code" ? "Code" : applying ? "Odoo (redémarrage…)" : "Odoo"}
                      </button>
                    ))}
                  </div>
                ) : (
                  <span className="font-mono text-muted">
                    Odoo {working.odoo_version} · {working.url?.replace(/^https?:\/\//, "")}
                  </span>
                )}
                <a href={working.url ?? "#"} target="_blank" rel="noopener noreferrer" className="text-brand underline">
                  Ouvrir Odoo dans un onglet ↗
                </a>
              </div>
              <div className={`relative flex min-h-0 flex-1 flex-col ${lab.workspace && tab === "code" ? "hidden" : ""}`}>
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
                  key={frameKey}
                  src={working.url ?? undefined}
                  title="Odoo du lab"
                  className="min-h-[60vh] w-full flex-1 border-0 bg-white"
                />
                {applying && (
                  <div
                    role="status"
                    className="absolute inset-0 z-10 flex items-center justify-center bg-surface/90 px-6 text-center text-sm"
                  >
                    Odoo redémarre avec votre code… Il sera de nouveau disponible dans quelques secondes.
                  </div>
                )}
              </div>
              {lab.workspace && (
                <div className={tab === "code" ? "flex min-h-0 flex-1 flex-col" : "hidden"}>
                  <LabWorkspace
                    sessionId={working.id}
                    onApplyingChange={setApplying}
                    onApplied={() => setFrameKey((n) => n + 1)}
                  />
                </div>
              )}
            </>
          ) : (
            <div className="mx-auto w-full max-w-2xl px-4 py-10">
              <Link href={adv ? "/aventure" : "/labs"} className="text-sm text-muted hover:text-foreground">
                {adv ? "← La montagne" : "← Tous les labs"}
              </Link>
              <p className="label mt-4">
                {adv ? `Aventure · étape ${adv.ville}` : `${moduleLabel(lab.module)} · ${NIVEAUX[lab.niveau] ?? lab.niveau}`}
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
          {/* Comme dans le bac à sable : les identifiants Odoo d'abord, sans avoir à faire défiler la mission. */}
          {working?.consultant && (
            <div className="mb-6 space-y-2">
              <p className="label">Accès administrateur</p>
              <CopyField label="Identifiant" value={working.consultant.login} />
              <CopyField label="Mot de passe" value={working.consultant.password} />
            </div>
          )}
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
            <div className="mt-6">
              <div className="flex flex-wrap gap-2">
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
      {working && <LabTerminal sessionId={working.id} defaultOpen={!lab.workspace} />}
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
