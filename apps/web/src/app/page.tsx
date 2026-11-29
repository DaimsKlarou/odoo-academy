import Link from "next/link";
import { PALIERS } from "@/lib/paliers";

const PRINCIPES = [
  {
    titre: "Une vraie instance Odoo par exercice",
    texte: "Vous configurez, codez et corrigez sur votre propre base, avec terminal et éditeur intégrés.",
  },
  {
    titre: "Des tickets client, pas seulement des QCM",
    texte: "Des demandes réelles et floues à diagnostiquer, corriger et expliquer au client.",
  },
  {
    titre: "Une correction automatique",
    texte: "Chaque exercice est vérifié sur votre base : configuration, scénario métier, tests de code, infrastructure.",
  },
];

export default function Home() {
  return (
    <div className="mx-auto max-w-5xl px-4">
      <section className="py-14 sm:py-20">
        <p className="text-sm font-medium uppercase tracking-wide text-brand">Formation complète</p>
        <h1 className="mt-3 max-w-3xl text-3xl font-semibold leading-tight sm:text-5xl">
          De la première configuration au rôle de responsable des systèmes d&apos;information.
        </h1>
        <p className="mt-5 max-w-2xl text-lg text-muted">
          Paramétrage de bout en bout, modules sur mesure, débogage, indicateurs de décision, hébergement Docker et
          Kubernetes, mise en production sécurisée : tout se pratique dans l&apos;application.
        </p>
        <div className="mt-8 flex flex-wrap gap-3">
          <Link
            href="/parcours"
            className="rounded-lg bg-brand px-5 py-2.5 font-medium text-white hover:bg-brand-strong dark:text-background"
          >
            Découvrir le parcours
          </Link>
        </div>
      </section>

      <section className="grid gap-4 pb-14 sm:grid-cols-3">
        {PRINCIPES.map((p) => (
          <div key={p.titre} className="rounded-xl border border-border bg-surface p-5">
            <h2 className="font-semibold">{p.titre}</h2>
            <p className="mt-2 text-sm text-muted">{p.texte}</p>
          </div>
        ))}
      </section>

      <section className="pb-20">
        <h2 className="text-xl font-semibold">{PALIERS.length} paliers progressifs</h2>
        <ol className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {PALIERS.map((palier) => (
            <li key={palier.slug} className="flex gap-3 rounded-xl border border-border bg-surface p-4">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand/10 font-mono text-sm font-semibold text-brand">
                {palier.numero}
              </span>
              <div>
                <h3 className="font-medium">{palier.titre}</h3>
                <p className="mt-1 text-sm text-muted">{palier.resume}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
