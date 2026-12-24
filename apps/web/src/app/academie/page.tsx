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
  lessons: { id: string; titre: string; duree_minutes: number; xp: number; validated: boolean; cible: number }[];
  /** Labs du module à la portée du grade ; `id` est nul tant que le cours n'est pas terminé. */
  labs: { id: string | null; titre: string; cible: number }[];
  /** Leçons qui s'ouvriront avec un grade supérieur. */
  a_venir: { grade: string; lecons: number }[];
  test: { available: boolean; passed: boolean; cooldown_until: string | null };
};
type Overview = { odoo_version: string; cible_titre: string; modules: Module[] };

const plural = (n: number, word: string) => `${n} ${word}${n > 1 ? "s" : ""}`;

function ModuleCard({ module, open, onToggle }: { module: Module; open: boolean; onToggle: () => void }) {
  const done = module.lessons.filter((l) => l.validated).length;
  const next = module.lessons.find((l) => !l.validated);
  return (
    <section className="panel mt-4">
      <button type="button" onClick={onToggle} className="flex w-full items-center justify-between gap-3 p-4 text-left" aria-expanded={open}>
        <span>
          <span className="block font-semibold">
            {moduleLabel(module.module)} {module.module_validated && <span className="text-sm text-ok">✓</span>}
          </span>
          <span className="text-xs text-muted">
            {done} / {plural(module.lessons.length, "leçon")}
            {module.labs.length > 0 && ` · ${plural(module.labs.length, "lab")}`}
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
          </div>
          {module.labs.length > 0 && (
            <div className="mt-5">
              <h3 className="label">Mise en pratique</h3>
              <ul className="mt-2 space-y-2 text-sm">
                {module.labs.map((lab) => (
                  <li key={lab.titre}>
                    {lab.id ? (
                      <Link
                        href={`/labs/${lab.id}`}
                        target="_blank"
                        rel="noopener"
                        className="flex items-center justify-between gap-3 rounded-lg border border-border p-3 hover:border-brand"
                      >
                        <span className="font-medium">{lab.titre}</span>
                        <span className="shrink-0 text-brand">Ouvrir le lab →</span>
                      </Link>
                    ) : (
                      <span className="flex items-center gap-3 rounded-lg border border-dashed border-border p-3 text-muted">
                        <span aria-hidden>🔒</span>
                        {lab.titre}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
              {module.lab_locked && (
                <p className="mt-2 text-xs text-muted">
                  Un lab s&apos;ouvre à la fin des leçons de son niveau, ou en réussissant le test de niveau.
                </p>
              )}
            </div>
          )}
          {module.a_venir.length > 0 && (
            <p className="mt-5 rounded-lg bg-brand/5 p-3 text-sm text-muted">
              La suite de ce module vous attend plus tard :{" "}
              {module.a_venir.map((step) => `${plural(step.lecons, "leçon")} au grade ${step.grade}`).join(", ")}.
            </p>
          )}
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
  const later = current.modules.flatMap((code) => byCode[code]?.a_venir ?? [])[0]?.grade;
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
      {data && (
        <p className="mt-1 text-sm text-muted">
          Vous voyez les cours jusqu&apos;au niveau <strong className="text-foreground">{data.cible_titre}</strong>. Les
          suivants s&apos;ouvrent au fil de vos grades.
        </p>
      )}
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
      {data && modules.length === 0 && (
        <p className="mt-8 text-sm text-muted">
          {later
            ? `Cette piste s'ouvrira avec le grade ${later}. Avancez d'abord dans les pistes ouvertes.`
            : "Cette piste arrive bientôt."}
        </p>
      )}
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
