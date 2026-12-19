"use client";

/** Fiches : les publications de la communauté (par défaut) et les fiches de révision de chaque grade (`?vue=revision`). */

import { useEffect, useState } from "react";
import { Feed } from "@/components/blog/feed";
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
    <div>
      <h2 className="text-xl font-semibold">L&apos;essentiel de chaque grade</h2>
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

function FichesTabs() {
  // Rendu côté navigateur seulement (sous RequireAuth, après la session) : l'adresse est lisible dès le départ.
  const [vue, setVue] = useState<"publications" | "revision">(() =>
    new URLSearchParams(window.location.search).get("vue") === "revision" ? "revision" : "publications",
  );
  function choose(next: "publications" | "revision") {
    setVue(next);
    const url = new URL(window.location.href);
    if (next === "revision") url.searchParams.set("vue", "revision");
    else url.searchParams.delete("vue");
    window.history.replaceState(null, "", url);
  }
  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <p className="label">Fiches</p>
      <h1 className="mt-1 font-display text-2xl font-semibold">Apprendre ensemble</h1>
      <div className="mt-4 mb-6 flex gap-1 border-b border-border" role="tablist">
        {(
          [
            ["publications", "Publications"],
            ["revision", "Fiches de révision"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={vue === id}
            onClick={() => choose(id)}
            className={`-mb-px border-b-2 px-4 py-2 text-sm font-semibold transition ${vue === id ? "border-brand text-brand" : "border-transparent text-muted hover:text-foreground"}`}
          >
            {label}
          </button>
        ))}
      </div>
      {vue === "publications" ? <Feed /> : <Fiches />}
    </div>
  );
}

export default function FichesPage() {
  return (
    <RequireAuth>
      <FichesTabs />
    </RequireAuth>
  );
}
