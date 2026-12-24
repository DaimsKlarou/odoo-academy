"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api, ApiError, type Parcours } from "@/lib/api";
import { moduleLabel, TRACKS } from "@/lib/modules";

type Module = {
  module: string;
  module_validated: boolean;
  lessons: { id: string; titre: string; duree_minutes: number; xp: number; validated: boolean; lab: string | null }[];
  test: { available: boolean; passed: boolean };
};
type Academie = { odoo_version: string; modules: Module[] };

const TRACK_STYLE: Record<string, { icon: string; gradient: string }> = {
  fondations: { icon: "🧱", gradient: "from-[#1e293b] to-[#334155]" },
  fonctionnel: { icon: "🧾", gradient: "from-[#714b67] to-[#57374f]" },
  technique: { icon: "🧩", gradient: "from-[#017e84] to-[#0f5f64]" },
  devops: { icon: "🚀", gradient: "from-[#2563eb] to-[#1e40af]" },
  projet: { icon: "🗂️", gradient: "from-[#b45309] to-[#78350f]" },
};

function ProgressRing({ value }: { value: number }) {
  const radius = 18;
  const circumference = 2 * Math.PI * radius;
  return (
    <svg width="48" height="48" viewBox="0 0 48 48" role="img" aria-label={`${value} % validé`}>
      <circle cx="24" cy="24" r={radius} fill="none" stroke="var(--border)" strokeWidth="5" />
      <circle
        cx="24"
        cy="24"
        r={radius}
        fill="none"
        stroke="var(--ok)"
        strokeWidth="5"
        strokeLinecap="round"
        strokeDasharray={`${(circumference * value) / 100} ${circumference}`}
        transform="rotate(-90 24 24)"
      />
      <text x="24" y="28" textAnchor="middle" fontSize="11" fontWeight="700" fill="var(--foreground)">
        {value}
      </text>
    </svg>
  );
}

function ModuleCard({ mod, recommended, step }: { mod: Module; recommended: boolean; step?: number }) {
  const done = mod.lessons.filter((l) => l.validated).length;
  const percent = mod.lessons.length ? Math.round((100 * done) / mod.lessons.length) : 0;
  const minutes = mod.lessons.reduce((n, l) => n + l.duree_minutes, 0);
  const xp = mod.lessons.reduce((n, l) => n + l.xp, 0);
  const next = mod.lessons.find((l) => !l.validated);
  return (
    <li className={`panel flex flex-col p-5 ${recommended ? "border-brand ring-1 ring-brand/30" : ""}`}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="label">
            {step ? `Étape ${step}` : "Module"} · {mod.lessons.length} leçon{mod.lessons.length > 1 ? "s" : ""}
          </p>
          <h3 className="mt-1 text-lg leading-snug font-bold">{moduleLabel(mod.module)}</h3>
        </div>
        <ProgressRing value={percent} />
      </div>
      <ul className="mt-3 flex flex-wrap gap-1.5">
        {mod.lessons.slice(0, 4).map((l) => (
          <li
            key={l.id}
            className={`rounded-full border px-2.5 py-0.5 text-xs ${l.validated ? "border-ok/50 bg-ok/10 text-ok" : "border-border text-muted"}`}
          >
            {l.validated && "✓ "}
            {l.titre.length > 34 ? `${l.titre.slice(0, 33)}…` : l.titre}
          </li>
        ))}
      </ul>
      <div className="mt-4 flex items-center justify-between text-xs text-muted">
        <span>{minutes} min</span>
        <span className="font-mono">{xp} XP</span>
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        {next ? (
          <Link href={`/academie/${next.id}`} className="btn-primary text-sm">
            {done === 0 ? "Commencer" : "Continuer"}
          </Link>
        ) : (
          <span className="rounded-xl bg-ok/10 px-3 py-2 text-sm font-semibold text-ok">✓ Module validé</span>
        )}
        {mod.test.available && !mod.test.passed && !mod.module_validated && (
          <Link href={`/academie/test/${mod.module}`} className="text-sm text-brand underline">
            Passer le test de niveau
          </Link>
        )}
      </div>
    </li>
  );
}

function Path() {
  const [parcours, setParcours] = useState<Parcours | null>(null);
  const [missing, setMissing] = useState(false);
  const [academie, setAcademie] = useState<Academie | null>(null);

  useEffect(() => {
    api<Academie>("/academie").then(setAcademie, () => setAcademie(null));
    api<Parcours>("/me/parcours").then(setParcours, (e) => {
      if (e instanceof ApiError && e.status === 404) setMissing(true);
    });
  }, []);

  const byCode = Object.fromEntries((academie?.modules ?? []).map((m) => [m.module, m]));
  const recommended = (parcours?.modules ?? []).map((m) => m.code)
    // Un module dont toutes les leçons s'ouvrent avec un grade supérieur n'est pas encore à suivre.
    .filter((code) => byCode[code]?.lessons.length);
  const total = academie?.modules.reduce((n, m) => n + m.lessons.length, 0) ?? 0;
  const done = academie?.modules.reduce((n, m) => n + m.lessons.filter((l) => l.validated).length, 0) ?? 0;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <section className="overflow-hidden rounded-3xl bg-gradient-to-br from-[#020617] via-[#1b1330] to-[#0b3b40] p-8 text-slate-100 sm:p-10">
        <p className="font-mono text-xs tracking-[0.25em] text-[#c4a1ba]">VOTRE PARCOURS</p>
        {parcours ? (
          <>
            <h1 className="mt-3 text-4xl leading-tight font-extrabold">
              {parcours.poste} · Odoo {parcours.odoo_version}
            </h1>
            <p className="mt-3 max-w-2xl text-lg text-slate-300">{parcours.raison_version}</p>
            <p className="mt-4 inline-flex items-center gap-2 rounded-full bg-white/10 px-4 py-1.5 text-sm font-semibold">
              🎯 Objectif : {parcours.grade_cible_titre}
            </p>
            {parcours.conseils.length > 0 && (
              <ul className="mt-5 grid gap-2 sm:grid-cols-2">
                {parcours.conseils.map((c) => (
                  <li key={c} className="rounded-xl bg-white/5 p-3 text-sm text-slate-200">
                    💡 {c}
                  </li>
                ))}
              </ul>
            )}
          </>
        ) : (
          <>
            <h1 className="mt-3 text-4xl font-extrabold">Un parcours fait pour vous</h1>
            <p className="mt-3 max-w-2xl text-lg text-slate-300">
              Répondez à quelques questions : poste visé, expérience, version d&apos;Odoo. Nous construisons la
              feuille de route adaptée.
            </p>
          </>
        )}
        <div className="mt-6 flex flex-wrap items-center gap-4">
          <Link href="/bienvenue" className="btn-primary bg-white !text-[#1b1330] hover:bg-slate-200">
            {missing ? "Personnaliser mon parcours" : "Modifier mes réponses"}
          </Link>
          <span className="text-sm text-slate-300">
            {done} / {total} leçons validées
          </span>
        </div>
      </section>

      {recommended.length > 0 && (
        <section className="mt-10">
          <h2 className="text-2xl font-extrabold">Votre feuille de route</h2>
          <p className="mt-1 text-muted">Les modules dans l&apos;ordre recommandé pour votre poste.</p>
          <ol className="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {recommended.map((code, index) => (
              <ModuleCard key={code} mod={byCode[code]} recommended={index === 0} step={index + 1} />
            ))}
          </ol>
        </section>
      )}

      <section className="mt-12">
        <h2 className="text-2xl font-extrabold">Tout le programme</h2>
        {TRACKS.map((track) => {
          const mods = track.modules.map((c) => byCode[c]).filter((m): m is Module => !!m && m.lessons.length > 0);
          if (mods.length === 0) return null;
          const style = TRACK_STYLE[track.code] ?? TRACK_STYLE.fonctionnel;
          return (
            <div key={track.code} className="mt-8">
              <div className={`flex items-center gap-3 rounded-2xl bg-gradient-to-r ${style.gradient} px-5 py-3 text-white`}>
                <span aria-hidden className="text-2xl">
                  {style.icon}
                </span>
                <h3 className="text-xl font-bold">{track.label}</h3>
                <span className="ml-auto font-mono text-sm opacity-80">
                  {mods.length} module{mods.length > 1 ? "s" : ""}
                </span>
              </div>
              <ul className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {mods.map((m) => (
                  <ModuleCard key={m.module} mod={m} recommended={false} />
                ))}
              </ul>
            </div>
          );
        })}
      </section>
    </div>
  );
}

export default function ParcoursPage() {
  return (
    <RequireAuth>
      <Path />
    </RequireAuth>
  );
}
