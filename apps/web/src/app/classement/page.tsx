"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";

type Board = { ligue: string; participe: boolean; lignes: { rang: number; pseudo: string; points: number; moi: boolean }[] };

function Leaderboard() {
  const [board, setBoard] = useState<Board | null>(null);
  const [periode, setPeriode] = useState<"semaine" | "total">("semaine");
  const [vue, setVue] = useState<"ligue" | "montagne">("ligue");
  useEffect(() => {
    api<Board>(`/classement?periode=${periode}&vue=${vue}`).then(setBoard);
  }, [periode, vue]);
  if (!board) return <p className="px-4 py-8 text-sm text-muted">Chargement…</p>;
  return (
    <div className="mx-auto max-w-2xl px-4 py-8">
      <p className="label">Classement · ligue {board.ligue}</p>
      <h1 className="mt-1 text-2xl font-semibold">Votre ligue</h1>
      <p className="mt-1 text-sm text-muted">
        Ligue hebdomadaire : les points repartent de zéro chaque lundi. Seuls le pseudo et les points sont visibles.
      </p>
      <div className="mt-4 flex gap-2" role="tablist">
        {(["ligue", "montagne"] as const).map((v) => (
          <button
            key={v}
            type="button"
            role="tab"
            aria-selected={vue === v}
            onClick={() => setVue(v)}
            className={`rounded-xl border px-4 py-1.5 text-sm font-semibold ${vue === v ? "border-brand bg-brand/10 text-brand" : "border-border"}`}
          >
            {v === "ligue" ? "Ma ligue" : "⛰️ La montagne"}
          </button>
        ))}
      </div>
      <div className={`mt-3 flex gap-2 ${vue === "montagne" ? "hidden" : ""}`}>
        {(["semaine", "total"] as const).map((p) => (
          <button
            key={p}
            type="button"
            onClick={() => setPeriode(p)}
            className={`rounded-full border px-3 py-1 text-sm ${periode === p ? "border-brand bg-brand/10 text-brand" : "border-border"}`}
          >
            {p === "semaine" ? "Cette semaine" : "Depuis le début"}
          </button>
        ))}
      </div>
      {!board.participe && (
        <p className="panel mt-4 p-4 text-sm">
          Vous n&apos;apparaissez pas.{" "}
          <Link href="/reglages" className="text-brand underline">
            Choisissez un pseudo et activez la participation
          </Link>
          .
        </p>
      )}
      <ol className="panel mt-6 divide-y divide-border">
        {board.lignes.length === 0 && <li className="p-4 text-sm text-muted">Personne pour l&apos;instant.</li>}
        {board.lignes.map((l) => (
          <li key={l.pseudo} className={`flex items-center gap-3 p-3 ${l.moi ? "bg-brand/10" : ""}`}>
            <span className="w-8 font-mono text-muted">{l.rang}</span>
            <Link href={`/membres/${encodeURIComponent(l.pseudo)}`} className="flex-1 font-medium hover:text-brand">
              {l.pseudo}
            </Link>
            <span className="font-mono">{l.points} pts</span>
          </li>
        ))}
      </ol>
    </div>
  );
}

export default function ClassementPage() {
  return (
    <RequireAuth>
      <Leaderboard />
    </RequireAuth>
  );
}
