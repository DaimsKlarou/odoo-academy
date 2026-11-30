"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";

type Defi = {
  code: string;
  titre: string;
  niveau: string;
  detail: number;
  points: number;
  problemes: number;
  temps_reference_minutes: number;
  meilleur: number;
  corriges: number;
  resolu: boolean;
};
type Town = {
  id: number;
  nom: string;
  altitude: string;
  ambiance: string;
  seuil: number;
  debloquee: boolean;
  defis: Defi[];
};
type Overview = { points: number; odoo_version: string; villes: Town[] };

const DETAIL: Record<number, string> = {
  1: "Énoncé guidé",
  2: "Symptômes seuls",
  3: "Message vague",
  4: "Dossier complet",
};

function Adventure() {
  const [data, setData] = useState<Overview | null>(null);
  const [open, setOpen] = useState<number>(1);
  useEffect(() => {
    api<Overview>("/aventure").then((d) => {
      setData(d);
      // Ouvre la dernière ville débloquée qui propose encore un défi non résolu.
      const current = [...d.villes].reverse().find((t) => t.debloquee && t.defis.some((c) => !c.resolu));
      if (current) setOpen(current.id);
    });
  }, []);
  if (!data) return <p className="px-4 py-8 text-sm text-muted">Chargement…</p>;
  const solved = data.villes.reduce((n, t) => n + t.defis.filter((c) => c.resolu).length, 0);
  const total = data.villes.reduce((n, t) => n + t.defis.length, 0);
  const next = data.villes.find((t) => !t.debloquee);
  return (
    <div className="mx-auto max-w-5xl px-4 py-8">
      <p className="label">Mode Aventure · Odoo {data.odoo_version}</p>
      <h1 className="mt-1 text-3xl font-extrabold">L&apos;ascension des aventuriers Odoo</h1>
      <p className="mt-2 max-w-2xl text-muted">
        Chaque défi est une vraie instance Odoo, dans l&apos;état d&apos;un client en difficulté. Explorez, investiguez,
        trouvez les problèmes, corrigez-les puis validez. Plus vous montez, moins l&apos;énoncé vous guide : le sommet
        est une problématique client complète. Votre score dépend des problèmes corrigés et de votre temps.
      </p>
      <div className="mt-6 grid gap-3 sm:grid-cols-3">
        <div className="panel p-4">
          <p className="label">Points d&apos;aventure</p>
          <p className="mt-1 text-3xl font-extrabold">{data.points}</p>
        </div>
        <div className="panel p-4">
          <p className="label">Défis résolus</p>
          <p className="mt-1 text-3xl font-extrabold">
            {solved} <span className="text-lg text-muted">/ {total}</span>
          </p>
        </div>
        <div className="panel p-4">
          <p className="label">Prochaine ville</p>
          <p className="mt-1 text-lg font-bold">{next ? `${next.nom} · ${next.seuil} pts` : "Sommet atteint"}</p>
        </div>
      </div>
      <p className="mt-4 text-sm">
        <Link href="/classement" className="text-brand underline">
          Voir le classement de la montagne →
        </Link>
      </p>

      <ol className="mt-6 space-y-3">
        {[...data.villes].reverse().map((town) => {
          const done = town.defis.filter((c) => c.resolu).length;
          return (
            <li key={town.id} className={`panel overflow-hidden ${town.debloquee ? "" : "opacity-60"}`}>
              <button
                type="button"
                className="flex w-full items-center gap-4 p-4 text-left"
                onClick={() => town.debloquee && setOpen(open === town.id ? 0 : town.id)}
                aria-expanded={open === town.id}
                disabled={!town.debloquee}
              >
                <span
                  aria-hidden
                  className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-[#714b67] to-[#017e84] text-2xl text-white"
                >
                  {town.debloquee ? "⛰️" : "🔒"}
                </span>
                <span className="flex-1">
                  <span className="block text-lg font-bold">
                    {town.id}. {town.nom} <span className="text-sm font-normal text-muted">· {town.altitude}</span>
                  </span>
                  <span className="block text-sm text-muted">{town.ambiance}</span>
                </span>
                <span className="text-right text-sm">
                  {town.debloquee ? (
                    <span className="font-mono">
                      {done} / {town.defis.length}
                    </span>
                  ) : (
                    <span className="text-muted">{town.seuil} pts requis</span>
                  )}
                </span>
              </button>
              {open === town.id && town.debloquee && (
                <ul className="grid gap-2 border-t border-border p-4 sm:grid-cols-2">
                  {town.defis.length === 0 && (
                    <li className="text-sm text-muted">Les défis de cette ville arrivent bientôt.</li>
                  )}
                  {town.defis.map((c) => (
                    <li key={c.code}>
                      <Link
                        href={`/labs/${c.code}`} target="_blank" rel="noopener"
                        className={`flex h-full flex-col gap-1 rounded-xl border p-3 hover:border-brand ${
                          c.resolu ? "border-ok/50 bg-ok/10" : "border-border"
                        }`}
                      >
                        <span className="flex items-center justify-between font-mono text-xs text-muted">
                          {c.code.toUpperCase()}
                          <span>
                            {c.meilleur} / {c.points} pts
                          </span>
                        </span>
                        <span className="font-semibold">{c.titre}</span>
                        <span className="text-xs text-muted">
                          {DETAIL[c.detail]} · {c.problemes} problème{c.problemes > 1 ? "s" : ""} · réf.{" "}
                          {c.temps_reference_minutes} min
                          {c.corriges > 0 && !c.resolu ? ` · ${c.corriges} corrigé${c.corriges > 1 ? "s" : ""}` : ""}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
}

export default function AventurePage() {
  return (
    <RequireAuth>
      <Adventure />
    </RequireAuth>
  );
}
