"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";
import { moduleLabel } from "@/lib/modules";

type Overview = {
  odoo_version: string;
  modules: {
    module: string;
    module_validated: boolean;
    lessons: { id: string; titre: string; duree_minutes: number; xp: number; validated: boolean; lab: string | null }[];
    test: { available: boolean; passed: boolean; cooldown_until: string | null };
  }[];
};

function Academie() {
  const [data, setData] = useState<Overview | null>(null);
  useEffect(() => {
    api<Overview>("/academie").then(setData, () => setData(null));
  }, []);

  return (
    <div className="mx-auto max-w-4xl px-4 py-8">
      <p className="label">Académie{data ? ` · Odoo ${data.odoo_version}` : ""}</p>
      <h1 className="mt-1 text-2xl font-semibold sm:text-3xl">Cours</h1>
      <p className="mt-2 text-muted">
        Chaque leçon se termine par des exercices (70 % pour la valider), puis se pratique dans le lab du module.
        Vous connaissez déjà un module ? Passez son test de niveau.
      </p>
      {!data && <p className="mt-8 text-sm text-muted">Chargement…</p>}
      {data?.modules.map((module) => {
        const lab = module.lessons.find((l) => l.lab)?.lab;
        return (
          <section key={module.module} className="panel mt-6 p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-lg font-semibold">
                {moduleLabel(module.module)}{" "}
                {module.module_validated && <span className="text-sm text-ok">✓ niveau débutant validé</span>}
              </h2>
              {module.test.available && !module.test.passed && (
                <Link href={`/academie/test/${module.module}`} className="btn-secondary text-sm">
                  Je connais déjà : test de niveau
                </Link>
              )}
            </div>
            <ol className="mt-4 space-y-2">
              {module.lessons.map((lesson, index) => (
                <li key={lesson.id}>
                  <Link
                    href={`/academie/${lesson.id}`}
                    className="flex items-center gap-3 rounded-lg border border-border p-3 hover:border-brand"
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
                  </Link>
                </li>
              ))}
            </ol>
            {lab && (
              <Link href={`/labs/${lab}`} className="mt-4 inline-block text-sm text-brand underline">
                Mettre en pratique : lab du module →
              </Link>
            )}
          </section>
        );
      })}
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
