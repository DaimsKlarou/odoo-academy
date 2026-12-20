"use client";

/**
 * Étapes de l'ascension d'Abidjan : types partagés (réponse de GET /aventure), pastille d'étape, fenêtre d'incident et
 * itinéraire accessible. Appelé par app/aventure/page.tsx ; la carte 3D (adventure-map.tsx) affiche les mêmes
 * pastilles sur ses marqueurs. L'itinéraire reste toujours présent : il remplace la carte sans WebGL et sert aux
 * lecteurs d'écran.
 */
import { CheckCircleIcon, LockClosedIcon } from "@heroicons/react/24/solid";
import Link from "next/link";
import { useEffect, useRef } from "react";

export type Defi = {
  code: string;
  etude: boolean; // porte l'étude de cas complète de l'étape (sinon : défi d'entraînement)
  titre: string;
  niveau: string;
  detail: number;
  points: number;
  problemes: number;
  temps_reference_minutes: number;
  meilleur: number;
  corriges: number;
  resolu: boolean;
};

export type StageStatus = "verrouillee" | "active" | "terminee";

export type Stage = {
  id: number;
  entreprise: string;
  quartier: string;
  theme: string;
  coordonnees: [number, number];
  altitude: number;
  contexte: string;
  problematiques: string[];
  attendu: string;
  livrable: string;
  etude_prete: boolean;
  statut: StageStatus;
  defis: Defi[];
};

export const STATUS_LABEL: Record<StageStatus, string> = {
  verrouillee: "Verrouillée",
  active: "En cours",
  terminee: "Terminée",
};

const DETAIL: Record<number, string> = {
  1: "Énoncé guidé",
  2: "Symptômes seuls",
  3: "Message vague",
  4: "Dossier complet",
};

/** Pastille ronde d'une étape : cadenas (verrouillée), numéro en surbrillance (en cours) ou ✅ (terminée). */
export function StageBadge({ stage, size = "md" }: { stage: Stage; size?: "sm" | "md" }) {
  const box = size === "sm" ? "h-9 w-9 text-sm" : "h-12 w-12 text-lg";
  if (stage.statut === "terminee") {
    return (
      <span aria-hidden className={`${box} flex shrink-0 items-center justify-center rounded-full bg-ok text-white shadow-md`}>
        ✅
      </span>
    );
  }
  if (stage.statut === "verrouillee") {
    return (
      <span
        aria-hidden
        className={`${box} flex shrink-0 items-center justify-center rounded-full border border-white/70 bg-zinc-400/80 text-white opacity-70 shadow`}
      >
        <LockClosedIcon className="h-1/2 w-1/2" />
      </span>
    );
  }
  return (
    <span aria-hidden className={`${box} relative flex shrink-0 items-center justify-center`}>
      <span className="absolute inset-0 rounded-full bg-brand/40 motion-safe:animate-ping" />
      <span className="relative flex h-full w-full items-center justify-center rounded-full bg-gradient-to-br from-[#714b67] to-[#017e84] font-extrabold text-white shadow-lg ring-4 ring-white/80">
        {stage.id}
      </span>
    </span>
  );
}

function Difficulty({ level }: { level: number }) {
  return (
    <span className="inline-flex items-center gap-2" aria-label={`Difficulté ${level} sur 10`}>
      <span aria-hidden className="flex gap-0.5">
        {Array.from({ length: 10 }, (_, i) => (
          <span key={i} className={`h-2.5 w-1.5 rounded-sm ${i < level ? "bg-accent" : "bg-border"}`} />
        ))}
      </span>
      <span className="text-xs text-muted">Difficulté {level}/10</span>
    </span>
  );
}

/**
 * Fenêtre d'un incident (bulle sur la carte, panneau sur téléphone, ou fiche de l'itinéraire sans carte) : entreprise,
 * quartier, problème, difficulté, score et bouton qui ouvre le défi dans son instance Odoo (démarrage direct grâce
 * à ?demarrer=1, voir app/labs/[id]/page.tsx). Un incident verrouillé affiche ce qui l'ouvre, sans bouton.
 */
export function IncidentCard({
  stage,
  previous,
  onClose,
  autoFocus = false,
}: {
  stage: Stage;
  previous?: Stage;
  onClose?: () => void;
  autoFocus?: boolean;
}) {
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (autoFocus) closeRef.current?.focus({ preventScroll: true });
  }, [autoFocus, stage.id]);
  return (
    <section role="dialog" aria-modal="false" aria-labelledby={`incident-${stage.id}`} className="space-y-3 text-foreground">
      <div className="flex items-start gap-3">
        <StageBadge stage={stage} />
        <div className="min-w-0 flex-1">
          <p className="label">
            Incident {stage.id} · {stage.quartier}
          </p>
          <h2 id={`incident-${stage.id}`} className="text-lg leading-tight font-bold">
            {stage.entreprise}
          </h2>
          <p className="text-sm text-muted">{STATUS_LABEL[stage.statut]}</p>
        </div>
        {onClose && (
          <button
            ref={closeRef}
            type="button"
            onClick={onClose}
            className="rounded-lg px-2 py-1 text-muted hover:bg-border/50 focus-visible:ring-2 focus-visible:ring-brand/50 focus-visible:outline-none"
            aria-label="Fermer"
          >
            ✕
          </button>
        )}
      </div>
      {stage.contexte && <p className="text-sm text-muted">{stage.contexte}</p>}
      {stage.problematiques.length > 0 && (
        <div>
          <p className="text-xs font-semibold tracking-wide text-muted uppercase">Problématiques</p>
          <ol className="mt-1 list-decimal space-y-1 pl-5 text-sm">
            {stage.problematiques.map((p) => (
              <li key={p}>{p}</li>
            ))}
          </ol>
        </div>
      )}
      <Difficulty level={stage.id} />
      {(stage.attendu || stage.livrable) && (
        <details className="rounded-xl border border-border px-3 py-2 text-sm">
          <summary className="cursor-pointer font-semibold">Travail attendu et livrable</summary>
          {stage.attendu && <p className="mt-2">{stage.attendu}</p>}
          {stage.livrable && (
            <p className="mt-2 text-muted">
              <span className="font-semibold text-foreground">Livrable : </span>
              {stage.livrable}
            </p>
          )}
        </details>
      )}
      {!stage.etude_prete && (
        <p className="rounded-xl border border-accent/40 bg-accent/10 p-3 text-xs">
          L&apos;étude de cas complète de cette entreprise est en préparation. En attendant, un défi d&apos;entraînement
          plus court ouvre l&apos;étape suivante.
        </p>
      )}
      {stage.defis.map((c) => (
        <div key={c.code} className="space-y-1 rounded-xl bg-border/30 p-3">
          <p className="text-xs text-muted">{c.etude ? "Étude de cas" : "Défi d'entraînement"}</p>
          <p className="font-semibold">{c.titre}</p>
          <p className="text-xs text-muted">
            {DETAIL[c.detail]} · {c.problemes} problème{c.problemes > 1 ? "s" : ""} · réf. {c.temps_reference_minutes} min
            · meilleur score {c.meilleur} / {c.points}
            {c.corriges > 0 && !c.resolu ? ` · ${c.corriges} corrigé${c.corriges > 1 ? "s" : ""}` : ""}
          </p>
        </div>
      ))}
      {stage.statut === "verrouillee" ? (
        <p className="flex items-start gap-2 rounded-xl bg-border/40 p-3 text-sm text-muted">
          <LockClosedIcon aria-hidden className="mt-0.5 h-4 w-4 shrink-0" />
          {previous
            ? `S'ouvre quand le défi de l'étape ${previous.id} (${previous.entreprise}) est validé par ses tests automatiques.`
            : "Incident verrouillé."}
        </p>
      ) : (
        stage.defis.map((c) => (
          <Link
            key={c.code}
            href={`/labs/${c.code}?demarrer=1`}
            target="_blank"
            rel="noopener"
            className="btn-primary w-full"
          >
            {stage.statut === "terminee"
              ? "Rejouer dans une nouvelle instance"
              : c.etude
                ? "Résoudre dans son instance"
                : "Résoudre le défi d'entraînement"}
          </Link>
        ))
      )}
      {stage.statut === "terminee" && (
        <p className="flex items-center gap-2 text-sm text-ok">
          <CheckCircleIcon aria-hidden className="h-4 w-4" /> Validé par les tests : l&apos;étape suivante est ouverte.
        </p>
      )}
    </section>
  );
}

/** Itinéraire des 10 étapes, du pied (Adjamé) au sommet (Yopougon). */
export function StageList({
  stages,
  selectedId,
  onSelect,
}: {
  stages: Stage[];
  selectedId: number | null;
  onSelect: (id: number) => void;
}) {
  return (
    <ol className="space-y-2" aria-label="Itinéraire de l'ascension">
      {stages.map((stage) => (
        <li key={stage.id}>
          <button
            type="button"
            onClick={() => onSelect(stage.id)}
            aria-current={stage.statut === "active" ? "step" : undefined}
            aria-pressed={selectedId === stage.id}
            className={`flex w-full items-center gap-3 rounded-xl border p-3 text-left transition hover:border-brand ${
              selectedId === stage.id ? "border-brand bg-brand/5" : "border-border"
            } ${stage.statut === "verrouillee" ? "opacity-70" : ""}`}
          >
            <StageBadge stage={stage} size="sm" />
            <span className="min-w-0 flex-1">
              <span className="block truncate font-semibold">
                {stage.id}. {stage.entreprise}
              </span>
              <span className="block truncate text-xs text-muted">
                {stage.quartier} · {stage.theme}
              </span>
            </span>
            <span className="shrink-0 text-right text-xs text-muted">
              <span className="block">{STATUS_LABEL[stage.statut]}</span>
              <span className="block font-mono">{stage.altitude} m</span>
            </span>
          </button>
        </li>
      ))}
    </ol>
  );
}
