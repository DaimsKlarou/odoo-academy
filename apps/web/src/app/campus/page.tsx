"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api, ApiError, type Lab, type LabSession, type Parcours } from "@/lib/api";
import { moduleLabel, NIVEAUX } from "@/lib/modules";
import { useSession } from "@/lib/session";

type Grade = { level: number; title: string; xp_required: number };
type Progression = {
  xp: number;
  grade: Grade;
  next_grade: Grade | null;
  xp_to_next_grade: number | null;
  today: { active_seconds: number; goal_seconds: number; goal_met: boolean };
  streak: { current: number; best: number };
};

type InterviewOverview = {
  cible: {
    title: string;
    contenu_disponible: boolean;
    conditions_ok: boolean;
    cooldown_until: string | null;
    en_cours: string | null;
  } | null;
};

function InterviewCard({ interview }: { interview: InterviewOverview }) {
  const cible = interview.cible;
  if (!cible || !cible.contenu_disponible) return null;
  const ready = cible.conditions_ok && !cible.cooldown_until;
  const status = cible.en_cours
    ? "Entretien en cours : reprenez-le avant la fin du temps."
    : cible.cooldown_until
      ? `Prochaine tentative le ${new Date(cible.cooldown_until).toLocaleString("fr-FR", { dateStyle: "medium", timeStyle: "short" })}.`
      : ready
        ? "Vous remplissez les conditions : l'entretien est disponible."
        : "Validez les conditions d'accès pour passer l'entretien.";
  return (
    <Link
      href="/entretien"
      className={`panel mt-6 flex flex-wrap items-center justify-between gap-3 p-4 ${ready || cible.en_cours ? "border-brand" : ""}`}
    >
      <span>
        <span className="label">Entretien d&apos;embauche</span>
        <span className="mt-1 block font-medium">Devenir {cible.title}</span>
        <span className="block text-sm text-muted">{status}</span>
      </span>
      <span className={ready || cible.en_cours ? "btn-primary" : "btn-secondary"}>
        {cible.en_cours ? "Reprendre" : ready ? "Passer l'entretien" : "Voir les conditions"}
      </span>
    </Link>
  );
}

const WIDTHS = ["w-0", "w-1/12", "w-2/12", "w-3/12", "w-4/12", "w-5/12", "w-6/12", "w-7/12", "w-8/12", "w-9/12",
  "w-10/12", "w-11/12", "w-full"]; // prettier-ignore

function Bar({ value, max }: { value: number; max: number }) {
  const ratio = max > 0 ? Math.min(1, value / max) : 1;
  return (
    <div className="mt-2 h-2 overflow-hidden rounded-full bg-border">
      <div className={`h-full rounded-full bg-brand ${WIDTHS[Math.round(ratio * 12)]}`} />
    </div>
  );
}

function Dashboard() {
  const { user } = useSession();
  const [progression, setProgression] = useState<Progression | null>(null);
  const [parcours, setParcours] = useState<Parcours | null>(null);
  const [labs, setLabs] = useState<Lab[]>([]);
  const [current, setCurrent] = useState<LabSession | null>(null);
  const [noProfile, setNoProfile] = useState(false);
  const [interview, setInterview] = useState<InterviewOverview | null>(null);
  const [certificates, setCertificates] = useState<{ numero: string; grade_titre: string }[]>([]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const [prog, path, catalog, session, entretien, certs] = await Promise.allSettled([
        api<Progression>("/me/progression"),
        api<Parcours>("/me/parcours"),
        api<Lab[]>("/labs"),
        api<LabSession>("/labs/sessions/current"),
        api<InterviewOverview>("/entretiens"),
        api<{ numero: string; grade_titre: string }[]>("/certificats"),
      ]);
      if (cancelled) return;
      if (prog.status === "fulfilled") setProgression(prog.value);
      if (path.status === "fulfilled") setParcours(path.value);
      else if (path.reason instanceof ApiError && path.reason.status === 404) setNoProfile(true);
      if (catalog.status === "fulfilled") setLabs(catalog.value);
      if (session.status === "fulfilled" && session.value.claimed) setCurrent(session.value);
      if (entretien.status === "fulfilled") setInterview(entretien.value);
      if (certs.status === "fulfilled") setCertificates(certs.value);
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // Prochains labs : dans l'ordre des modules du parcours recommandé.
  const order = parcours?.modules.map((m) => m.code) ?? [];
  const rank = (module: string) => (order.includes(module) ? order.indexOf(module) : order.length);
  const nextLabs = [...labs].sort((a, b) => rank(a.module) - rank(b.module)).slice(0, 4);
  const minutes = progression ? Math.floor(progression.today.active_seconds / 60) : 0;
  const goal = progression ? Math.round(progression.today.goal_seconds / 60) : 30;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <p className="label">Campus</p>
      <h1 className="mt-1 text-2xl font-semibold sm:text-3xl">Bonjour {user?.display_name}</h1>
      {parcours && (
        <p className="mt-1 text-muted">
          {parcours.poste} · Odoo {parcours.odoo_version} · objectif : {parcours.grade_cible_titre}
        </p>
      )}

      {noProfile && (
        <div className="panel mt-6 border-brand p-5">
          <p className="font-medium">Personnalisez votre parcours pour commencer.</p>
          <Link href="/bienvenue" className="btn-primary mt-3">
            Répondre au questionnaire
          </Link>
        </div>
      )}

      {current && (
        <Link href={`/labs/${current.lab_id}`} className="panel mt-6 flex items-center justify-between border-brand p-4">
          <span>
            <span className="label">Mission en cours</span>
            <span className="mt-1 block font-medium">
              {labs.find((l) => l.id === current.lab_id)?.titre ?? current.lab_id}
            </span>
          </span>
          <span className="btn-primary">Reprendre</span>
        </Link>
      )}

      <div className="mt-6 grid gap-4 md:grid-cols-3">
        <section className="panel p-5">
          <p className="label">Grade</p>
          <p className="mt-2 text-lg font-semibold">{progression?.grade.title ?? "…"}</p>
          {progression?.next_grade ? (
            <>
              <Bar value={progression.xp} max={progression.next_grade.xp_required || 1} />
              <p className="mt-2 text-sm text-muted">
                {progression.xp} XP · encore {progression.xp_to_next_grade} XP puis un entretien pour devenir{" "}
                <strong>{progression.next_grade.title}</strong>
              </p>
            </>
          ) : (
            <p className="mt-2 text-sm text-muted">{progression?.xp ?? 0} XP</p>
          )}
        </section>

        <section className="panel p-5">
          <p className="label">Objectif du jour</p>
          <p className="mt-2 text-lg font-semibold">
            {minutes} / {goal} min {progression?.today.goal_met && <span className="text-ok">✓</span>}
          </p>
          <Bar value={minutes} max={goal} />
          <p className="mt-2 text-sm text-muted">La régularité compte plus que la durée.</p>
        </section>

        <section className="panel p-5">
          <p className="label">Série</p>
          <p className="mt-2 text-lg font-semibold">
            {progression?.streak.current ?? 0} jour{(progression?.streak.current ?? 0) > 1 ? "s" : ""}
          </p>
          <p className="mt-2 text-sm text-muted">Record : {progression?.streak.best ?? 0} jours</p>
        </section>
      </div>

      {interview && <InterviewCard interview={interview} />}
      {certificates.length > 0 && (
        <p className="mt-3 text-sm text-muted">
          Certificats :{" "}
          {certificates.map((c, i) => (
            <span key={c.numero}>
              {i > 0 && " · "}
              <Link href={`/certificats/${c.numero}`} className="text-brand underline">
                {c.grade_titre}
              </Link>
            </span>
          ))}
        </p>
      )}

      <section className="mt-8">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Vos prochains labs</h2>
          <Link href="/labs" className="text-sm text-brand underline">
            Tous les labs
          </Link>
        </div>
        <p className="mt-1 text-sm text-muted">
          Chaque module se pratique sur un vrai Odoo : c&apos;est dans les labs que vous gagnez de l&apos;expérience.
        </p>
        <ul className="mt-4 grid gap-3 sm:grid-cols-2">
          {nextLabs.map((lab) => (
            <li key={lab.id}>
              <Link href={`/labs/${lab.id}`} className="panel block h-full p-4 hover:border-brand">
                <span className="label">
                  {moduleLabel(lab.module)} · {NIVEAUX[lab.niveau] ?? lab.niveau}
                </span>
                <span className="mt-1 block font-medium">{lab.titre}</span>
                <span className="mt-1 block text-sm text-muted">
                  {lab.ticket.client} · {lab.ticket.priorite} · {lab.xp} XP
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

export default function CampusPage() {
  return (
    <RequireAuth>
      <Dashboard />
    </RequireAuth>
  );
}
