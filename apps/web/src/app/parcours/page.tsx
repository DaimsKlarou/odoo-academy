import type { Metadata } from "next";
import { ParcoursPersonnel } from "@/components/parcours-personnel";
import { PALIERS } from "@/lib/paliers";

export const metadata: Metadata = { title: "Parcours" };

export default function ParcoursPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-12">
      <h1 className="text-2xl font-semibold sm:text-3xl">Votre parcours</h1>
      <p className="mt-3 text-muted">
        Chaque palier se débloque quand les exercices du précédent sont validés. Connecté, vous voyez ici le parcours
        construit à partir de vos réponses au questionnaire d&apos;orientation.
      </p>

      <ParcoursPersonnel />

      <h2 className="mt-12 text-lg font-semibold">Le programme complet</h2>
      <ol className="relative mt-6 border-l-2 border-border pl-8">
        {PALIERS.map((palier, index) => {
          const ouvert = index === 0;
          return (
            <li key={palier.slug} className="mb-10 last:mb-0">
              <span
                className={`absolute -left-[17px] flex h-8 w-8 items-center justify-center rounded-full border-2 font-mono text-sm font-semibold ${
                  ouvert ? "border-brand bg-brand text-white dark:text-background" : "border-border bg-surface text-muted"
                }`}
              >
                {palier.numero}
              </span>
              <div className="rounded-xl border border-border bg-surface p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="font-semibold">{palier.titre}</h2>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                      ouvert ? "bg-accent/20 text-foreground" : "bg-border/60 text-muted"
                    }`}
                  >
                    {ouvert ? "Disponible" : "Verrouillé"}
                  </span>
                </div>
                <p className="mt-2 text-sm text-muted">{palier.resume}</p>
                <ul className="mt-3 flex flex-wrap gap-2">
                  {palier.themes.map((theme) => (
                    <li key={theme} className="rounded-md bg-background px-2 py-1 text-xs text-muted">
                      {theme}
                    </li>
                  ))}
                </ul>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
