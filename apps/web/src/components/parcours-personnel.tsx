"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, ApiError, type Parcours } from "@/lib/api";
import { useSession } from "@/lib/session";

/** Parcours recommandé à l'apprenant connecté (calculé par l'API à partir du questionnaire). */
export function ParcoursPersonnel() {
  const { user, loading } = useSession();
  const [parcours, setParcours] = useState<Parcours | null>(null);
  const [missing, setMissing] = useState(false);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    (async () => {
      try {
        const result = await api<Parcours>("/me/parcours");
        if (!cancelled) setParcours(result);
      } catch (err) {
        if (!cancelled && err instanceof ApiError && err.status === 404) setMissing(true);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [user]);

  if (loading || !user) return null;
  if (missing) {
    return (
      <div className="mt-8 rounded-xl border border-brand bg-brand/5 p-5">
        <p className="font-medium">Votre parcours n&apos;est pas encore personnalisé.</p>
        <Link href="/bienvenue" className="btn-primary mt-3">
          Répondre au questionnaire
        </Link>
      </div>
    );
  }
  if (!parcours) return null;

  return (
    <section className="mt-8 rounded-xl border border-brand bg-surface p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-brand">Votre parcours personnalisé</p>
          <h2 className="mt-1 text-xl font-semibold">
            {parcours.poste} · Odoo {parcours.odoo_version}
          </h2>
        </div>
        <Link href="/bienvenue" className="text-sm text-brand underline">
          Modifier mes réponses
        </Link>
      </div>
      <p className="mt-2 text-sm text-muted">{parcours.raison_version}</p>
      <p className="mt-2 text-sm">
        Objectif : grade {parcours.grade_cible} · <strong>{parcours.grade_cible_titre}</strong>
      </p>

      {parcours.conseils.length > 0 && (
        <ul className="mt-4 space-y-1 rounded-lg bg-accent/10 p-3 text-sm">
          {parcours.conseils.map((conseil) => (
            <li key={conseil}>• {conseil}</li>
          ))}
        </ul>
      )}

      <h3 className="mt-6 font-semibold">Fondations techniques à suivre</h3>
      <ul className="mt-2 flex flex-wrap gap-2">
        {parcours.fondations.map((fondation) => (
          <li key={fondation.code} className="rounded-md bg-background px-2 py-1 text-xs">
            {fondation.code} · {fondation.titre}
          </li>
        ))}
      </ul>

      <h3 className="mt-6 font-semibold">Modules, dans l&apos;ordre recommandé</h3>
      <ol className="mt-2 grid gap-2 sm:grid-cols-2">
        {parcours.modules.map((module, index) => (
          <li key={module.code}>
            <Link
              href={`/labs#${module.code}`}
              className="flex items-center gap-3 rounded-lg border border-border p-3 hover:border-brand"
            >
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand/10 font-mono text-xs font-semibold text-brand">
                {index + 1}
              </span>
              <span>
                <span className="block text-sm font-medium">{module.label}</span>
                <span className="block text-xs text-muted">{module.raison}</span>
              </span>
            </Link>
          </li>
        ))}
      </ol>
    </section>
  );
}
