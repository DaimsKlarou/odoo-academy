"use client";

/**
 * Mode Aventure : l'ascension d'Abidjan en 10 étapes, sur une carte 3D (components/aventure/adventure-map.tsx) avec
 * l'itinéraire accessible en dessous (components/aventure/stage-list.tsx). Données : GET /aventure ; une étape ne
 * s'ouvre que lorsque le correcteur automatique a validé le défi de la précédente (règle appliquée par l'API).
 */
import dynamic from "next/dynamic";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import type { MapFocus } from "@/components/aventure/adventure-map";
import { IncidentCard, type Stage, StageList } from "@/components/aventure/stage-list";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";

const AdventureMap = dynamic(() => import("@/components/aventure/adventure-map"), {
  ssr: false,
  loading: () => <p className="flex h-full items-center justify-center text-sm text-muted">Chargement de la carte…</p>,
});

type Overview = { points: number; odoo_version: string; etapes: Stage[] };

function hasWebGL(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return Boolean(canvas.getContext("webgl2") ?? canvas.getContext("webgl"));
  } catch {
    return false;
  }
}

function Adventure() {
  const [data, setData] = useState<Overview | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [focus, setFocus] = useState<MapFocus | null>(null);
  const mapPanel = useRef<HTMLDivElement>(null);
  const [mapMode, setMapMode] = useState<"3d" | "liste" | null>(null);
  const [reducedMotion, setReducedMotion] = useState(false);

  const load = useCallback(
    () =>
      api<Overview>("/aventure").then((d) => {
        setData(d);
        setMapMode((cur) => cur ?? (hasWebGL() ? "3d" : "liste"));
        setReducedMotion(window.matchMedia("(prefers-reduced-motion: reduce)").matches);
      }),
    [],
  );

  useEffect(() => {
    load();
    // Retour d'un onglet de défi : un défi validé ouvre l'étape suivante sans recharger la page.
    const refresh = () => document.visibilityState === "visible" && load();
    document.addEventListener("visibilitychange", refresh);
    return () => document.removeEventListener("visibilitychange", refresh);
  }, [load]);

  const onFailure = useCallback(() => setMapMode("liste"), []);

  // Itinéraire et boutons : ouvrir l'incident et y amener la caméra (le seul cas où elle bouge sans la souris).
  const goTo = useCallback((target: number | "ensemble") => {
    setFocus((f) => ({ target, seq: (f?.seq ?? 0) + 1 }));
    if (target !== "ensemble") {
      setSelected(target);
      // Sous 1024 px, l'itinéraire est sous la carte : on remonte jusqu'à elle.
      if (window.innerWidth < 1024) mapPanel.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, []);

  if (!data) return <p className="px-4 py-8 text-sm text-muted">Chargement…</p>;
  const stages = data.etapes;
  const done = stages.filter((s) => s.statut === "terminee").length;
  const active = stages.find((s) => s.statut === "active");
  const current = stages.find((s) => s.id === selected);
  const previous = current ? stages.find((s) => s.id === current.id - 1) : undefined;

  return (
    <div className="mx-auto max-w-6xl px-4 py-6">
      <p className="label">Mode Aventure · Odoo {data.odoo_version}</p>
      <h1 className="mt-1 text-3xl font-extrabold">L&apos;ascension d&apos;Abidjan</h1>
      <p className="mt-2 max-w-3xl text-muted">
        Explorez la ville et cliquez sur un incident : dix entreprises, du grossiste d&apos;Adjamé à l&apos;usine de
        Yopougon. Chaque défi est une vraie instance Odoo
        dans l&apos;état d&apos;un client en difficulté : à vous de trouver la méthode. L&apos;étape suivante s&apos;ouvre
        quand les tests automatiques confirment que tout est corrigé, sans rien casser.
      </p>

      <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm">
        <span>
          <strong className="text-lg">{done}</strong> <span className="text-muted">/ {stages.length} étapes validées</span>
        </span>
        <span>
          <strong className="text-lg">{data.points}</strong> <span className="text-muted">points d&apos;aventure</span>
        </span>
        <span className="text-muted">{active ? `En cours : ${active.entreprise}` : "Sommet atteint"}</span>
        <Link href="/classement" className="text-brand underline">
          Classement de la montagne →
        </Link>
      </div>

      <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
        {mapMode === "3d" ? (
          <div
            ref={mapPanel}
            className="panel relative h-[62vh] min-h-[400px] min-w-0 scroll-mt-20 overflow-hidden p-0 sm:h-[70vh] sm:min-h-[460px]"
          >
            <AdventureMap
              stages={stages}
              selectedId={selected}
              onSelect={setSelected}
              focus={focus}
              reducedMotion={reducedMotion}
              onFailure={onFailure}
            />
            <div className="absolute top-3 right-3 z-10 flex gap-2">
              <button type="button" className="btn-secondary bg-surface/90 px-3 py-1.5 text-sm" onClick={() => goTo("ensemble")}>
                Vue d&apos;ensemble
              </button>
              {active && (
                <button
                  type="button"
                  className="btn-secondary bg-surface/90 px-3 py-1.5 text-sm"
                  onClick={() => goTo(active.id)}
                >
                  Étape en cours
                </button>
              )}
            </div>
          </div>
        ) : (
          mapMode === "liste" && (
            <div className="panel p-4 text-sm text-muted">
              La carte 3D n&apos;est pas disponible sur cet appareil (WebGL absent ou fond de carte injoignable).
              L&apos;itinéraire donne accès à toutes les étapes.
            </div>
          )
        )}

        <aside className="min-w-0 space-y-4">
          {/* Sans carte, la fenêtre de l'incident s'affiche ici. */}
          {mapMode === "liste" && current && (
            <div className="panel p-4">
              <IncidentCard stage={current} previous={previous} onClose={() => setSelected(null)} />
            </div>
          )}
          <div className="panel p-4">
            <h2 className="mb-3 font-bold">Itinéraire</h2>
            <StageList stages={stages} selectedId={selected} onSelect={goTo} />
          </div>
        </aside>
      </div>
    </div>
  );
}

export default function AventurePage() {
  return (
    <RequireAuth>
      <Adventure />
    </RequireAuth>
  );
}
