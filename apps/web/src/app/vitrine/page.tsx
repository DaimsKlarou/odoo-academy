"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";
import { useSession } from "@/lib/session";

type Vitrine = {
  points: number;
  medailles: { lab: string; titre: string; odoo_version: string; metal: "bronze" | "argent" | "or" }[];
  trophees: { code: string; label: string; obtenu: boolean }[];
  certificats: { numero: string; grade_titre: string; mention: string }[];
  modules_valides: string[];
  lecons_validees: number;
};

const METAL: Record<string, string> = { or: "#d4a017", argent: "#9aa4ae", bronze: "#b06a33" };

function Showcase() {
  const { user } = useSession();
  const [data, setData] = useState<Vitrine | null>(null);
  useEffect(() => {
    api<Vitrine>("/vitrine").then(setData);
  }, []);
  if (!data) return <p className="px-4 py-8 text-sm text-muted">Chargement…</p>;
  return (
    <div className="mx-auto max-w-4xl px-4 py-8">
      <p className="label">Vitrine · profil</p>
      <h1 className="mt-1 text-2xl font-semibold">{user?.display_name}</h1>
      <p className="mt-1 text-muted">
        {user?.xp} XP · {data.points} points · {data.lecons_validees} leçons · {data.modules_valides.length} modules
      </p>

      <h2 className="mt-8 text-lg font-semibold">Médailles</h2>
      {data.medailles.length === 0 && <p className="mt-2 text-sm text-muted">Résolvez un ticket pour gagner une médaille.</p>}
      <ul className="mt-3 grid gap-3 sm:grid-cols-2">
        {data.medailles.map((m) => (
          <li key={`${m.lab}-${m.odoo_version}`} className="panel flex items-center gap-3 p-3">
            <svg width="36" height="36" viewBox="0 0 36 36" aria-label={`Médaille ${m.metal}`} role="img">
              <circle cx="18" cy="18" r="15" fill={METAL[m.metal]} />
              <circle cx="18" cy="18" r="10" fill="none" stroke="#fff" strokeOpacity="0.6" />
            </svg>
            <span className="text-sm">
              <span className="block font-medium">{m.titre}</span>
              <span className="text-muted">
                {m.metal} · Odoo {m.odoo_version}
              </span>
            </span>
          </li>
        ))}
      </ul>

      <h2 className="mt-8 text-lg font-semibold">Trophées</h2>
      <ul className="mt-3 grid gap-2 sm:grid-cols-3">
        {data.trophees.map((t) => (
          <li key={t.code} className={`panel p-3 text-sm ${t.obtenu ? "border-accent" : "opacity-50"}`}>
            {t.obtenu ? "🏆" : "○"} {t.label}
          </li>
        ))}
      </ul>

      <h2 className="mt-8 text-lg font-semibold">Certificats</h2>
      {data.certificats.length === 0 && <p className="mt-2 text-sm text-muted">Réussissez un entretien pour en obtenir un.</p>}
      <ul className="mt-3 space-y-2">
        {data.certificats.map((c) => (
          <li key={c.numero}>
            <Link href={`/certificats/${c.numero}`} className="text-brand underline">
              {c.grade_titre} · mention {c.mention} · {c.numero}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function VitrinePage() {
  return (
    <RequireAuth>
      <Showcase />
    </RequireAuth>
  );
}
