"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";

type Application = {
  nom: string;
  technique: string;
  edition: "Community" | "Enterprise";
  resume: string;
  lien: string | null;
  doc_url: string | null;
};
type Famille = { id: string; titre: string; resume: string; applications: Application[] };
type Apercu = {
  titre: string;
  introduction: string;
  couvertes: string[];
  transverses: { nom: string; resume: string }[];
  runbot: { url: string; titre: string; introduction: string; etapes: string[]; precautions: string[] };
  documentation: { url: string; resume: string };
  familles: Famille[];
};

// Recherche insensible à la casse et aux accents (« ecran » trouve « Écran de cuisine »).
const fold = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

function External({ href, className, children }: { href: string; className?: string; children: React.ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className={className}>
      {children}
    </a>
  );
}

function AppCard({ app }: { app: Application }) {
  const enterprise = app.edition === "Enterprise";
  return (
    <li className="rounded-xl border border-border p-4">
      <div className="flex items-start justify-between gap-3">
        <h3 className="font-semibold">{app.nom}</h3>
        <span
          className={`shrink-0 rounded-full border px-2 py-0.5 text-xs ${
            enterprise ? "border-accent/50 bg-accent/10 text-accent" : "border-ok/50 bg-ok/10 text-ok"
          }`}
        >
          {app.edition}
        </span>
      </div>
      <p className="mt-0.5 font-mono text-xs text-muted">{app.technique}</p>
      <p className="mt-2 text-sm leading-relaxed">{app.resume}</p>
      {app.lien && <p className="mt-2 text-sm leading-relaxed text-muted">{app.lien}</p>}
      {app.doc_url && (
        <External href={app.doc_url} className="mt-3 inline-block text-sm text-brand underline">
          Documentation ↗
        </External>
      )}
    </li>
  );
}

function Runbot({ data }: { data: Apercu }) {
  const { runbot, documentation } = data;
  return (
    <section className="panel mt-8 border-brand p-5" aria-labelledby="runbot-titre">
      <p className="label">Pour vérifier par vous-même</p>
      <h2 id="runbot-titre" className="mt-1 text-lg font-semibold">
        {runbot.titre}
      </h2>
      <p className="mt-2 text-sm leading-relaxed">{runbot.introduction}</p>
      <ol className="mt-4 list-decimal space-y-2 pl-5 text-sm leading-relaxed">
        {runbot.etapes.map((etape) => (
          <li key={etape}>{etape}</li>
        ))}
      </ol>
      <ul className="mt-4 space-y-2 rounded-xl bg-brand/10 p-3 text-sm leading-relaxed">
        {runbot.precautions.map((precaution) => (
          <li key={precaution}>⚠ {precaution}</li>
        ))}
      </ul>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <External href={runbot.url} className="btn-primary">
          Ouvrir Runbot ↗
        </External>
        <External href={documentation.url} className="btn-secondary">
          Documentation officielle ↗
        </External>
      </div>
      <p className="mt-3 text-sm text-muted">{documentation.resume}</p>
    </section>
  );
}

function Contenu() {
  const [data, setData] = useState<Apercu | null>(null);
  const [failed, setFailed] = useState(false);
  const [query, setQuery] = useState("");
  useEffect(() => {
    api<Apercu>("/academie/apercu").then(setData, () => setFailed(true));
  }, []);

  const needle = fold(query.trim());
  const familles = useMemo(
    () =>
      (data?.familles ?? [])
        .map((famille) => ({
          ...famille,
          applications: needle
            ? famille.applications.filter((app) => fold(`${app.nom} ${app.technique} ${app.resume}`).includes(needle))
            : famille.applications,
        }))
        .filter((famille) => famille.applications.length > 0),
    [data, needle],
  );
  const total = data?.familles.reduce((n, famille) => n + famille.applications.length, 0) ?? 0;

  return (
    <div className="mx-auto max-w-4xl px-4 py-8">
      <Link href="/academie" className="text-sm text-muted hover:text-foreground">
        ← Cours
      </Link>
      <p className="label mt-3">Académie</p>
      <h1 className="mt-1 text-2xl font-semibold sm:text-3xl">{data?.titre ?? "Les autres applications Odoo"}</h1>
      {failed && (
        <p role="alert" className="mt-6 text-sm text-bad">
          {"L'aperçu n'a pas pu être chargé. Réessayez dans un instant."}
        </p>
      )}
      {!data && !failed && <p className="mt-6 text-sm text-muted">Chargement…</p>}
      {data && (
        <>
          <p className="mt-2 leading-relaxed text-muted">{data.introduction}</p>

          <Runbot data={data} />

          <section className="mt-8" aria-labelledby="couvertes-titre">
            <h2 id="couvertes-titre" className="text-lg font-semibold">
              Ce que la formation approfondit
            </h2>
            <ul className="mt-3 flex flex-wrap gap-2">
              {data.couvertes.map((nom) => (
                <li key={nom} className="rounded-full border border-ok/50 bg-ok/10 px-3 py-1 text-sm text-ok">
                  ✓ {nom}
                </li>
              ))}
            </ul>
            <ul className="mt-3 space-y-1 text-sm text-muted">
              {data.transverses.map((t) => (
                <li key={t.nom}>
                  <span className="font-medium text-foreground">{t.nom}</span> : {t.resume}
                </li>
              ))}
            </ul>
          </section>

          <section className="mt-10" aria-labelledby="autres-titre">
            <h2 id="autres-titre" className="text-lg font-semibold">
              {total} autres applications, en bref
            </h2>
            <label className="mt-3 block">
              <span className="sr-only">Rechercher une application</span>
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Rechercher une application ou un besoin (ex. signature, stock, paie…)"
                className="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm"
              />
            </label>
            {familles.length === 0 && <p className="mt-4 text-sm text-muted">Aucune application ne correspond.</p>}
            {familles.map((famille) => (
              <div key={famille.id} className="mt-8">
                <h3 className="text-base font-semibold">
                  {famille.titre} <span className="font-mono text-xs text-muted">({famille.applications.length})</span>
                </h3>
                <p className="mt-1 text-sm text-muted">{famille.resume}</p>
                <ul className="mt-3 grid gap-3 sm:grid-cols-2">
                  {famille.applications.map((app) => (
                    <AppCard key={app.technique} app={app} />
                  ))}
                </ul>
              </div>
            ))}
          </section>
        </>
      )}
    </div>
  );
}

export default function ApercuPage() {
  return (
    <RequireAuth>
      <Contenu />
    </RequireAuth>
  );
}
