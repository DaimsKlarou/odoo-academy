"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";

type Board = { ligue: string; participe: boolean; lignes: { rang: number; pseudo: string; points: number; moi: boolean }[] };

function Leaderboard() {
  const [board, setBoard] = useState<Board | null>(null);
  useEffect(() => {
    api<Board>("/classement").then(setBoard);
  }, []);
  if (!board) return <p className="px-4 py-8 text-sm text-muted">Chargement…</p>;
  return (
    <div className="mx-auto max-w-2xl px-4 py-8">
      <p className="label">Classement · ligue {board.ligue}</p>
      <h1 className="mt-1 text-2xl font-semibold">Votre ligue</h1>
      <p className="mt-1 text-sm text-muted">Seuls le pseudo et les points sont visibles. Participation facultative.</p>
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
            <span className="flex-1 font-medium">{l.pseudo}</span>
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
