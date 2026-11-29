"use client";

import { useEffect, useState } from "react";
import { LessonContent } from "@/components/lesson-content";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";

type Fiche = { grade: number; titre: string; contenu: string; ouverte: boolean };

function Fiches() {
  const [fiches, setFiches] = useState<Fiche[] | null>(null);
  useEffect(() => {
    api<Fiche[]>("/fiches").then(setFiches, () => setFiches([]));
  }, []);
  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <p className="label">Fiches de révision</p>
      <h1 className="mt-1 text-2xl font-semibold">L&apos;essentiel de chaque grade</h1>
      {!fiches && <p className="mt-6 text-sm text-muted">Chargement…</p>}
      {fiches?.map((f) => (
        <article key={f.grade} className="panel mt-6 p-5">
          <p className="label">Grade {f.grade}</p>
          <h2 className="mt-1 text-lg font-semibold">{f.titre}</h2>
          {f.ouverte ? (
            <LessonContent source={f.contenu} />
          ) : (
            <p className="mt-2 text-sm text-muted">Disponible quand vous préparerez l&apos;entretien de ce grade.</p>
          )}
        </article>
      ))}
    </div>
  );
}

export default function FichesPage() {
  return (
    <RequireAuth>
      <Fiches />
    </RequireAuth>
  );
}
