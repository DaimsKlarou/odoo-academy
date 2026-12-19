"use client";

/**
 * Panneau « Classement en direct » du tableau de bord : top 5 de la ligue avec podium, mis à jour à chaque visite.
 * Lit GET /classement (pseudo et points seulement) ; appelé par app/campus/page.tsx.
 */
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Board = {
  ligue: string;
  participe: boolean;
  lignes: { rang: number; pseudo: string; points: number; moi: boolean }[];
};

const MEDALS = ["🥇", "🥈", "🥉"];

export function LeaderboardCard() {
  const [board, setBoard] = useState<Board | null>(null);
  useEffect(() => {
    api<Board>("/classement?periode=total").then(setBoard, () => setBoard(null));
  }, []);

  return (
    <section className="panel overflow-hidden">
      <header className="bg-gradient-to-br from-[#1b1330] to-[#0b3b40] p-5 text-slate-100">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-extrabold tracking-wide">CLASSEMENT</h2>
          <span className="rounded-full bg-teal-400/20 px-2.5 py-0.5 text-xs font-semibold text-teal-200">● EN DIRECT</span>
        </div>
        <p className="mt-1 text-sm text-slate-300">Les meilleurs de la ligue {board?.ligue ?? ""}</p>
      </header>
      <ol className="divide-y divide-border">
        {board && board.lignes.length === 0 && <li className="p-4 text-sm text-muted">Personne pour l&apos;instant : soyez le premier.</li>}
        {board?.lignes.slice(0, 5).map((row) => (
          <li key={row.pseudo} className={`flex items-center gap-3 px-4 py-3 ${row.moi ? "bg-brand/10" : ""}`}>
            <span className="w-8 text-center text-lg">{MEDALS[row.rang - 1] ?? <span className="font-mono text-sm text-muted">{row.rang}</span>}</span>
            <span
              aria-hidden
              className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-[#714b67] to-[#017e84] text-sm font-bold text-white"
            >
              {row.pseudo.slice(0, 1).toUpperCase()}
            </span>
            <Link href={`/membres/${encodeURIComponent(row.pseudo)}`} className="flex-1 font-semibold hover:text-brand">
              @{row.pseudo}
            </Link>
            <span className="font-mono text-sm">{row.points} pts</span>
          </li>
        ))}
      </ol>
      <footer className="flex items-center justify-between border-t border-border px-4 py-3 text-sm">
        <span className="text-muted">
          {board?.participe === false ? "Vous n'apparaissez pas (réglages)" : `${board?.lignes.length ?? 0} participant(s)`}
        </span>
        <Link href="/classement" className="font-semibold text-brand">
          Voir tout →
        </Link>
      </footer>
    </section>
  );
}
