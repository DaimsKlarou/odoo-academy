"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { LeaderboardCard } from "@/components/leaderboard-card";
import { Radar, type RadarAxis } from "@/components/radar";
import { RequireAuth } from "@/components/require-auth";
import { Showcase } from "@/components/showcase";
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
    version_ok: boolean;
    versions: string[];
    conditions_ok: boolean;
    cooldown_until: string | null;
    en_cours: string | null;
  } | null;
};
type Academie = {
  modules: { module: string; lessons: { id: string; titre: string; duree_minutes: number; validated: boolean }[] }[];
};

const LADDER: { level: number; title: string; xp: number }[] = [
  { level: 0, title: "Étudiant", xp: 0 },
  { level: 1, title: "Stagiaire Odoo", xp: 0 },
  { level: 2, title: "Consultant fonctionnel junior", xp: 1500 },
  { level: 3, title: "Développeur Odoo junior", xp: 4000 },
  { level: 4, title: "Consultant-développeur confirmé", xp: 7500 },
  { level: 5, title: "Expert technique", xp: 11000 },
  { level: 6, title: "Ingénieur DevOps Odoo", xp: 15000 },
  { level: 7, title: "Responsable SI / architecte", xp: 30000 },
];

function Bar({ value, max, tone = "brand" }: { value: number; max: number; tone?: "brand" | "ok" }) {
  const ratio = max > 0 ? Math.min(100, Math.round((100 * value) / max)) : 100;
  return (
    <div className="mt-3 h-2.5 overflow-hidden rounded-full bg-border" role="progressbar" aria-valuenow={ratio} aria-valuemin={0} aria-valuemax={100}>
      <div
        className={`h-full rounded-full ${tone === "ok" ? "bg-ok" : "bg-gradient-to-r from-[#714b67] to-[#017e84]"}`}
        style={{ width: `${ratio}%` }}
      />
    </div>
  );
}

function InterviewCard({ interview, xpReady }: { interview: InterviewOverview; xpReady: boolean }) {
  const cible = interview.cible;
  if (!cible) return null;
  if (!cible.contenu_disponible) {
    // Sans entretien rédigé, la carte reste visible : l'apprenant sait pourquoi son grade ne change pas.
    return (
      <Link href="/entretien" className="panel flex flex-wrap items-center justify-between gap-3 p-5">
        <span>
          <span className="label">Entretien d&apos;embauche</span>
          <span className="mt-1 block text-lg font-bold">Devenir {cible.title}</span>
          <span className="block text-sm text-muted">
            {xpReady
              ? "XP atteinte : l'entretien de ce grade arrive bientôt, vous pourrez le passer dès sa sortie."
              : "Gagnez de l'XP : l'entretien de ce grade arrive bientôt."}
          </span>
        </span>
        <span className="btn-secondary">Voir</span>
      </Link>
    );
  }
  const ready = cible.conditions_ok && !cible.cooldown_until;
  const status = cible.en_cours
    ? "Entretien en cours : reprenez-le avant la fin du temps."
    : cible.cooldown_until
      ? `Prochaine tentative le ${new Date(cible.cooldown_until).toLocaleString("fr-FR", { dateStyle: "medium", timeStyle: "short" })}.`
      : !cible.version_ok
        ? `Cet entretien se passe en Odoo ${cible.versions.join(", ")}.`
        : ready
        ? "Vous remplissez les conditions : l'entretien est disponible."
        : "Validez les conditions d'accès pour passer l'entretien.";
  return (
    <Link
      href="/entretien"
      className={`panel flex flex-wrap items-center justify-between gap-3 p-5 ${ready || cible.en_cours ? "border-brand" : ""}`}
    >
      <span>
        <span className="label">Entretien d&apos;embauche</span>
        <span className="mt-1 block text-lg font-bold">Devenir {cible.title}</span>
        <span className="block text-sm text-muted">{status}</span>
      </span>
      <span className={ready || cible.en_cours ? "btn-primary" : "btn-secondary"}>
        {cible.en_cours ? "Reprendre" : ready ? "Passer l'entretien" : "Voir les conditions"}
      </span>
    </Link>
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
  const [axes, setAxes] = useState<RadarAxis[]>([]);
  const [academie, setAcademie] = useState<Academie | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const [prog, path, catalog, session, entretien, radar, courses] = await Promise.allSettled([
        api<Progression>("/me/progression"),
        api<Parcours>("/me/parcours"),
        api<Lab[]>("/labs"),
        api<LabSession>("/labs/sessions/current"),
        api<InterviewOverview>("/entretiens"),
        api<{ axes: RadarAxis[] }>("/academie/radar"),
        api<Academie>("/academie"),
      ]);
      if (cancelled) return;
      if (prog.status === "fulfilled") setProgression(prog.value);
      if (path.status === "fulfilled") setParcours(path.value);
      else if (path.reason instanceof ApiError && path.reason.status === 404) setNoProfile(true);
      if (catalog.status === "fulfilled") setLabs(catalog.value);
      if (session.status === "fulfilled" && session.value.claimed) setCurrent(session.value);
      if (entretien.status === "fulfilled") setInterview(entretien.value);
      if (radar.status === "fulfilled") setAxes(radar.value.axes);
      if (courses.status === "fulfilled") setAcademie(courses.value);
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // Prochaine leçon : dans l'ordre des modules du parcours recommandé, puis du programme.
  const order = parcours?.modules.map((m) => m.code) ?? [];
  const rank = (module: string) => (order.includes(module) ? order.indexOf(module) : order.length);
  const nextLesson = [...(academie?.modules ?? [])]
    .sort((a, b) => rank(a.module) - rank(b.module))
    .flatMap((m) => m.lessons.map((l) => ({ ...l, module: m.module })))
    .find((l) => !l.validated);
  const nextLabs = [...labs].sort((a, b) => rank(a.module) - rank(b.module)).slice(0, 4);
  const minutes = progression ? Math.floor(progression.today.active_seconds / 60) : 0;
  const goal = progression ? Math.round(progression.today.goal_seconds / 60) : 30;
  const level = progression?.grade.level ?? 0;
  const xp = progression?.xp ?? 0;
  const name = user?.pseudo ?? user?.display_name ?? "";
  const done = axes.reduce((n, a) => n + a.validees, 0);
  const total = axes.reduce((n, a) => n + a.total, 0);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <p className="label">Campus · Abidjan</p>
      <h1 className="mt-1 text-4xl font-extrabold">Bienvenue, {user?.display_name}</h1>
      {parcours ? (
        <p className="mt-2 max-w-2xl text-lg text-muted">
          Vous visez le poste de <strong className="text-foreground">{parcours.poste}</strong> sur Odoo{" "}
          {parcours.odoo_version}. Voici votre prochaine étape pour atteindre {parcours.grade_cible_titre}.
        </p>
      ) : (
        <p className="mt-2 max-w-2xl text-lg text-muted">
          Suivez les cours, validez chaque leçon par ses exercices, puis passez l&apos;entretien d&apos;embauche.
        </p>
      )}

      <div className="mt-6 flex flex-wrap gap-3">
        {noProfile ? (
          <Link href="/bienvenue" className="btn-primary px-6 py-3 text-base">
            Personnaliser mon parcours
          </Link>
        ) : nextLesson ? (
          <Link href={`/academie/${nextLesson.id}`} className="btn-primary px-6 py-3 text-base">
            ▶ {done === 0 ? "Commencer le premier cours" : `Continuer : ${nextLesson.titre}`}
          </Link>
        ) : (
          <Link href="/academie" className="btn-primary px-6 py-3 text-base">
            Voir tous les cours
          </Link>
        )}
        <Link href="/aventure" className="btn-secondary px-6 py-3 text-base">
          ⛰️ Mode Aventure
        </Link>
        <Link href="/ville" className="btn-secondary px-6 py-3 text-base">
          🏙️ La ville
        </Link>
        <Link href="/entrainement" className="btn-secondary px-6 py-3 text-base">
          ⚡ S&apos;entraîner
        </Link>
      </div>

      {current && (
        <Link href={`/labs/${current.lab_id}`} target="_blank" rel="noopener" className="panel mt-6 flex items-center justify-between border-brand p-4">
          <span>
            <span className="label">Mission en cours</span>
            <span className="mt-1 block font-semibold">{labs.find((l) => l.id === current.lab_id)?.titre ?? current.lab_id}</span>
          </span>
          <span className="btn-primary">Reprendre</span>
        </Link>
      )}

      <div className="mt-8 grid gap-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-2">
            <section className="panel p-6">
              <p className="label">Mon profil</p>
              <div className="mt-4 flex items-center gap-4">
                <span
                  aria-hidden
                  className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-[#714b67] to-[#017e84] text-3xl font-extrabold text-white shadow-lg"
                >
                  {name.slice(0, 1).toUpperCase()}
                </span>
                <span>
                  <span className="block text-xl font-extrabold">{user?.display_name}</span>
                  {user?.pseudo && <span className="text-sm font-semibold text-brand">@{user.pseudo}</span>}{" "}
                  <Link href="/reglages" className="text-sm text-muted underline">
                    Modifier
                  </Link>
                </span>
              </div>
              <p className="mt-5 text-lg font-bold">
                {progression?.grade.title ?? "…"} · <span className="font-mono">{xp} XP</span>
              </p>
              {progression?.next_grade ? (
                <>
                  <Bar value={xp} max={progression.next_grade.xp_required || 1} />
                  <p className="mt-2 text-sm text-muted">
                    Encore {progression.xp_to_next_grade} XP puis un entretien pour devenir{" "}
                    <strong>{progression.next_grade.title}</strong>.
                  </p>
                </>
              ) : (
                <p className="mt-2 text-sm text-muted">Grade maximal atteint.</p>
              )}
              <p className="mt-4 text-sm text-muted">
                {done} / {total} leçons validées
              </p>
              <Bar value={done} max={total} tone="ok" />
            </section>

            <section className="panel p-6">
              <p className="label">Radar des compétences</p>
              <div className="mt-2">{axes.length > 0 ? <Radar axes={axes} /> : <p className="text-sm text-muted">Chargement…</p>}</div>
            </section>
          </div>

          {interview && <InterviewCard interview={interview} xpReady={progression?.xp_to_next_grade === 0} />}
          {/* Vitrine (médailles, trophées, certificats obtenus) : ancienne page /vitrine, désormais ici. */}
          <Showcase />

          <section className="panel p-6">
            <h2 className="text-lg font-extrabold">Échelle des 7 grades</h2>
            <ol className="mt-4 grid gap-2 sm:grid-cols-2">
              {LADDER.map((step) => {
                const reached = level >= step.level;
                return (
                  <li
                    key={step.level}
                    className={`flex items-center gap-3 rounded-xl border p-3 ${
                      level === step.level ? "border-brand bg-brand/10" : reached ? "border-ok/40" : "border-border"
                    }`}
                  >
                    <span
                      className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg font-mono text-sm font-bold ${
                        reached ? "bg-ok text-white" : "bg-border text-muted"
                      }`}
                    >
                      {reached ? "✓" : step.level}
                    </span>
                    <span className="flex-1 text-sm font-semibold">{step.title}</span>
                    <span className="font-mono text-xs text-muted">{step.level === 0 ? "départ" : `${step.xp} XP`}</span>
                  </li>
                );
              })}
            </ol>
          </section>

          <section>
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-extrabold">Vos prochains labs</h2>
              <Link href="/labs" className="text-sm font-semibold text-brand">
                Tous les labs →
              </Link>
            </div>
            {nextLabs.length === 0 && (
              <p className="panel mt-3 p-4 text-sm text-muted">
                Aucun lab débloqué pour l&apos;instant : terminez le cours d&apos;un module, ou réussissez son test de
                niveau, et son lab apparaît ici.{" "}
                <Link href="/academie" className="font-semibold text-brand">
                  Aller aux cours →
                </Link>
              </p>
            )}
            <ul className="mt-3 grid gap-3 sm:grid-cols-2">
              {nextLabs.map((lab) => (
                <li key={lab.id}>
                  <Link href={`/labs/${lab.id}`} target="_blank" rel="noopener" className="panel block h-full p-4 hover:border-brand">
                    <span className="label">
                      {moduleLabel(lab.module)} · {NIVEAUX[lab.niveau] ?? lab.niveau}
                    </span>
                    <span className="mt-1 block font-semibold">{lab.titre}</span>
                    <span className="mt-1 block text-sm text-muted">
                      {lab.ticket.client} · {lab.ticket.priorite} · {lab.xp} XP
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        </div>

        <aside className="space-y-6">
          <LeaderboardCard />
          <section className="panel p-5">
            <p className="label">Objectif du jour</p>
            <p className="mt-2 text-2xl font-extrabold">
              {minutes} / {goal} min {progression?.today.goal_met && <span className="text-ok">✓</span>}
            </p>
            <Bar value={minutes} max={goal} tone={progression?.today.goal_met ? "ok" : "brand"} />
            <p className="mt-3 text-sm text-muted">
              🔥 Série : <strong className="text-foreground">{progression?.streak.current ?? 0} jour(s)</strong> · record{" "}
              {progression?.streak.best ?? 0}
            </p>
          </section>
        </aside>
      </div>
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
