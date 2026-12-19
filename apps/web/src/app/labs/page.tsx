"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { LabsTabs } from "@/components/labs-tabs";
import { RequireAuth } from "@/components/require-auth";
import { api, ApiError, labStateLabel, type Lab, type LabSession, type Profile } from "@/lib/api";
import { moduleLabel, NIVEAUX, TRACKS } from "@/lib/modules";

function Catalogue() {
  const [labs, setLabs] = useState<Lab[] | null>(null);
  const [current, setCurrent] = useState<LabSession | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState<string | null>(null);
  const router = useRouter();

  useEffect(() => {
    // Sans questionnaire d'orientation, on ne sait pas sur quelle version d'Odoo former l'apprenant.
    api<Profile>("/me/profile").then(
      (profile) => setVersion(profile.odoo_version ?? null),
      (err) => {
        if (err instanceof ApiError && err.status === 404) router.replace("/bienvenue");
      },
    );
    api<Lab[]>("/labs").then(setLabs, () => setError("Impossible de charger les labs pour l'instant."));
    api<LabSession>("/labs/sessions/current").then(setCurrent, (err) => {
      if (!(err instanceof ApiError && err.status === 404)) setError("Impossible de vérifier votre lab en cours.");
    });
  }, [router]);

  return (
    <div className="mx-auto max-w-5xl px-4 py-12">
      <LabsTabs className="mb-6" />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold sm:text-3xl">Labs</h1>
        {version && (
          <span className="flex items-center gap-3 text-sm">
            <span className="rounded-full bg-brand px-3 py-1 font-medium text-white dark:text-background">
              Odoo {version}
            </span>
            <Link href="/bienvenue" className="text-brand underline">
              Changer de version
            </Link>
          </span>
        )}
      </div>
      <p className="mt-2 text-muted">
        Chaque lab est un ticket client à résoudre sur votre propre instance Odoo. Un lab se débloque quand vous avez
        terminé le cours de son module ou réussi son test de niveau.
      </p>

      {current?.claimed && (
        <Link
          href={`/labs/${current.lab_id}`} target="_blank" rel="noopener"
          className="mt-6 flex items-center justify-between rounded-xl border border-brand bg-brand/5 p-4"
        >
          <span>
            <span className="font-medium">Lab en cours</span>
            <span className="ml-2 text-sm text-muted">{labStateLabel(current.status)}</span>
          </span>
          <span className="text-sm font-medium text-brand">Reprendre →</span>
        </Link>
      )}
      {error && (
        <p role="alert" className="mt-6 text-sm text-red-700 dark:text-red-300">
          {error}
        </p>
      )}
      {!labs && !error && <p className="mt-10 text-sm text-muted">Chargement…</p>}

      {labs && labs.length === 0 && (
        <div className="mt-10 rounded-xl border border-border bg-surface p-6">
          <p className="font-medium">Aucun lab débloqué pour l&apos;instant.</p>
          <p className="mt-1 text-sm text-muted">
            Terminez le cours d&apos;un module, ou réussissez son test de niveau : son lab s&apos;ouvre ici
            automatiquement.
          </p>
          <Link href="/academie" className="btn-primary mt-4 inline-block">
            Aller aux cours
          </Link>
        </div>
      )}

      {/* Seuls les modules dont le cours est terminé (ou le test de niveau réussi) ont des labs dans la liste. */}
      {labs &&
        TRACKS.map((track) => {
          const modules = track.modules.filter((code) => labs.some((lab) => lab.module === code));
          if (modules.length === 0) return null;
          return (
            <div key={track.code} className="mt-12">
              <h2 className="border-b border-border pb-2 text-xl font-semibold">{track.label}</h2>
              {modules.map((code) => (
                <section key={code} id={code} className="mt-6 scroll-mt-20">
                  <h3 className="text-lg font-semibold">{moduleLabel(code)}</h3>
                  <ul className="mt-3 grid gap-3 sm:grid-cols-2">
                    {labs
                      .filter((lab) => lab.module === code)
                      .map((lab) => (
                        <li key={lab.id}>
                          <Link
                            href={`/labs/${lab.id}`} target="_blank" rel="noopener"
                            className="block h-full rounded-xl border border-border bg-surface p-4 hover:border-brand"
                          >
                            <div className="flex items-center justify-between gap-2 text-xs">
                              <span className="rounded-full bg-brand/10 px-2 py-0.5 font-medium text-brand">
                                {NIVEAUX[lab.niveau] ?? lab.niveau}
                              </span>
                              <span className="text-muted">
                                {lab.ticket.priorite} · {lab.xp} XP
                              </span>
                            </div>
                            <h4 className="mt-2 font-medium">{lab.titre}</h4>
                            <p className="mt-1 text-sm text-muted">{lab.ticket.client}</p>
                          </Link>
                        </li>
                      ))}
                  </ul>
                </section>
              ))}
            </div>
          );
        })}
    </div>
  );
}

export default function LabsPage() {
  return (
    <RequireAuth>
      <Catalogue />
    </RequireAuth>
  );
}
