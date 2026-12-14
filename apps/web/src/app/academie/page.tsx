"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";
import { TRACKS, moduleLabel } from "@/lib/modules";

type Module = {
  module: string;
  module_validated: boolean;
  lab_locked: boolean;
  lessons: { id: string; titre: string; duree_minutes: number; xp: number; validated: boolean; lab: string | null }[];
  test: { available: boolean; passed: boolean; cooldown_until: string | null };
};
type Overview = { odoo_version: string; modules: Module[] };

function ModuleCard({ module, open, onToggle }: { module: Module; open: boolean; onToggle: () => void }) {
  const done = module.lessons.filter((l) => l.validated).length;
  const lab = module.lessons.find((l) => l.lab)?.lab;
  const next = module.lessons.find((l) => !l.validated);
  return (
    <section className="panel mt-4">
      <button type="button" onClick={onToggle} className="flex w-full items-center justify-between gap-3 p-4 text-left" aria-expanded={open}>
        <span>
          <span className="block font-semibold">
            {moduleLabel(module.module)} {module.module_validated && <span className="text-sm text-ok">✓</span>}
          </span>
          <span className="text-xs text-muted">
            {done} / {module.lessons.length} leçons validées
          </span>
        </span>
        <span className="flex items-center gap-3">
          <span className="hidden h-1.5 w-24 overflow-hidden rounded-full bg-border sm:block">
            <span
              className="block h-full bg-ok"
              style={{ width: `${module.lessons.length ? (100 * done) / module.lessons.length : 0}%` }}
            />
          </span>
          <span aria-hidden className="text-muted">
            {open ? "▴" : "▾"}
          </span>
        </span>
      </button>
      {open && (
        <div className="border-t border-border p-4">
          <ol className="space-y-2">
            {module.lessons.map((lesson, index) => (
              <li key={lesson.id}>
                <Link
                  href={`/academie/${lesson.id}`}
                  className={`flex items-center gap-3 rounded-lg border p-3 hover:border-brand ${
                    next?.id === lesson.id ? "border-brand" : "border-border"
                  }`}
                >
                  <span
                    className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full font-mono text-xs ${
                      lesson.validated ? "bg-ok text-white" : "bg-brand/10 text-brand"
                    }`}
                  >
                    {lesson.validated ? "✓" : index + 1}
                  </span>
                  <span className="flex-1">
                    <span className="block font-medium">{lesson.titre}</span>
                    <span className="block text-xs text-muted">
                      {lesson.duree_minutes} min · {lesson.xp} XP
                    </span>
                  </span>
                  {next?.id === lesson.id && <span className="text-xs text-brand">Suivante</span>}
                </Link>
              </li>
            ))}
          </ol>
          <div className="mt-4 flex flex-wrap gap-3 text-sm">
            {module.test.available && !module.test.passed && !module.module_validated && (
              <Link href={`/academie/test/${module.module}`} className="btn-secondary">
                Je connais déjà : test de niveau
              </Link>
            )}
            {lab && (
              <Link href={`/labs/${lab}`} target="_blank" rel="noopener" className="btn-secondary">
                Mettre en pratique : lab →
              </Link>
            )}
            {!lab && module.lab_locked && (
              <span className="text-muted">
                🔒 Lab débloqué à la fin du cours, ou en réussissant le test de niveau.
              </span>
            )}
          </div>
        </div>
      )}
    </section>
  );
}

function Academie() {
  const [data, setData] = useState<Overview | null>(null);
  const [track, setTrack] = useState(TRACKS[0].code);
  const [open, setOpen] = useState<string | null>(null);
  useEffect(() => {
    api<Overview>("/academie").then(setData, () => setData(null));
  }, []);

  const byCode = Object.fromEntries((data?.modules ?? []).map((m) => [m.module, m]));
  const current = TRACKS.find((t) => t.code === track)!;
  const modules = current.modules.map((code) => byCode[code]).filter((m): m is Module => !!m && m.lessons.length > 0);
  const total = data?.modules.reduce((n, m) => n + m.lessons.length, 0) ?? 0;
  const validated = data?.modules.reduce((n, m) => n + m.lessons.filter((l) => l.validated).length, 0) ?? 0;

  return (
    <div className="mx-auto max-w-4xl px-4 py-8">
      <p className="label">Académie{data ? ` · Odoo ${data.odoo_version}` : ""}</p>
      <h1 className="mt-1 text-2xl font-semibold sm:text-3xl">Cours</h1>
      <p className="mt-2 text-muted">
        Leçons courtes avec exercices (70 % pour valider), puis pratique dans les labs. {validated} / {total} leçons
        validées.
      </p>
      <div className="mt-6 flex flex-wrap gap-2" role="tablist">
        {TRACKS.map((t) => {
          const count = t.modules.reduce((n, code) => n + (byCode[code]?.lessons.length ?? 0), 0);
          return (
            <button
              key={t.code}
              type="button"
              role="tab"
              aria-selected={track === t.code}
              onClick={() => setTrack(t.code)}
              className={`rounded-full border px-3 py-1 text-sm ${
                track === t.code ? "border-brand bg-brand/10 text-brand" : "border-border text-muted hover:text-foreground"
              }`}
            >
              {t.label} <span className="font-mono text-xs">({count})</span>
            </button>
          );
        })}
      </div>
      {!data && <p className="mt-8 text-sm text-muted">Chargement…</p>}
      {data && modules.length === 0 && <p className="mt-8 text-sm text-muted">Cette piste arrive bientôt.</p>}
      {modules.map((module) => (
        <ModuleCard
          key={module.module}
          module={module}
          open={open === module.module}
          onToggle={() => setOpen(open === module.module ? null : module.module)}
        />
      ))}
      <Link href="/academie/apercu" className="panel mt-8 flex items-center justify-between gap-4 p-4 hover:border-brand">
        <span>
          <span className="block font-semibold">Et les autres applications Odoo ?</span>
          <span className="block text-sm text-muted">
            Un aperçu de celles que la formation n&apos;approfondit pas, et où les essayer sur Runbot.
          </span>
        </span>
        <span aria-hidden className="text-brand">
          →
        </span>
      </Link>
    </div>
  );
}

export default function AcademiePage() {
  return (
    <RequireAuth>
      <Academie />
    </RequireAuth>
  );
}
