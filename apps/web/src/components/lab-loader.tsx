"use client";

import { useEffect, useState } from "react";

/** Étapes réelles du démarrage d'un lab, renvoyées par l'API (LabSession.phase). */
const STEPS: { phase: string; label: string; width: string }[] = [
  { phase: "copie", label: "Copie de la base du client", width: "w-1/4" },
  { phase: "personnalisation", label: "Création de votre accès consultant", width: "w-2/4" },
  { phase: "demarrage", label: "Démarrage d'Odoo", width: "w-3/4" },
  { phase: "scenario", label: "Mise en place de la situation du client", width: "w-[88%]" },
  { phase: "pret", label: "Votre instance est prête", width: "w-full" },
];

const DELAY_MS = 3000;

/**
 * Animation d'attente : rien pendant les 3 premières secondes (un démarrage rapide ne doit pas clignoter),
 * puis les étapes, une barre de progression et le temps écoulé. Les animations sont désactivées pour les
 * personnes qui ont demandé à réduire les mouvements (classes motion-safe).
 */
export function LabLoader({ phase, since }: { phase: string | null; since: number }) {
  const [now, setNow] = useState(() => Date.now());
  const [mountedAt] = useState(() => Date.now()); // la reprise se compte depuis son affichage, pas depuis la création

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 500);
    return () => clearInterval(timer);
  }, []);

  const elapsed = Math.max(0, Math.round((now - since) / 1000));
  if (now - since < DELAY_MS) {
    return (
      <p className="mt-3 text-sm text-muted" aria-live="polite">
        Démarrage du lab…
      </p>
    );
  }

  // Reprise d'un lab mis en veille : la base et le travail sont intacts, seul Odoo redémarre (~15 s).
  if (phase === "reprise") {
    return (
      <div className="mt-4 rounded-xl border border-brand/40 bg-brand/5 p-5" role="status" aria-live="polite">
        <div className="flex items-center gap-3">
          <span
            aria-hidden
            className="h-5 w-5 rounded-full border-2 border-brand border-t-transparent motion-safe:animate-spin"
          />
          <p className="font-medium">Votre lab se réveille…</p>
          <span className="ml-auto font-mono text-xs text-muted">
            {Math.max(0, Math.round((now - mountedAt) / 1000))} s
          </span>
        </div>
        <p className="mt-3 text-sm text-muted">
          Il avait été mis en veille faute d&apos;activité. Votre travail est conservé : Odoo redémarre, quelques
          secondes suffisent.
        </p>
      </div>
    );
  }

  const index = STEPS.findIndex((step) => step.phase === phase);
  const current = index === -1 ? 0 : index;
  const firstBuild = phase === "modele";

  return (
    <div className="mt-4 rounded-xl border border-brand/40 bg-brand/5 p-5" role="status" aria-live="polite">
      <div className="flex items-center gap-3">
        <span
          aria-hidden
          className="h-5 w-5 rounded-full border-2 border-brand border-t-transparent motion-safe:animate-spin"
        />
        <p className="font-medium">Votre lab se prépare, merci de patienter…</p>
        <span className="ml-auto font-mono text-xs text-muted">{elapsed} s</span>
      </div>

      <div className="mt-4 h-2 overflow-hidden rounded-full bg-border">
        <div
          className={`h-full rounded-full bg-brand transition-all duration-700 ${
            firstBuild ? "w-1/12 motion-safe:animate-pulse" : STEPS[current].width
          }`}
        />
      </div>

      {firstBuild ? (
        <p className="mt-3 text-sm text-muted">
          Première utilisation de ce lab dans cette version d&apos;Odoo : la base du client est construite une fois
          pour toutes (quelques minutes). Les prochains démarrages prendront quelques secondes.
        </p>
      ) : (
        <ol className="mt-4 space-y-1.5 text-sm">
          {STEPS.slice(0, 3).map((step, i) => (
            <li key={step.phase} className={i <= current ? "text-foreground" : "text-muted"}>
              <span aria-hidden className="mr-2 inline-block w-4">
                {i < current ? "✓" : i === current ? "›" : "·"}
              </span>
              {step.label}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
