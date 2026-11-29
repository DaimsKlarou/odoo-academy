"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api, type Lab } from "@/lib/api";
import { MODULES } from "@/lib/modules";

/**
 * Ville d'Abidjan en vue isométrique : un quartier par module, un immeuble par client (ticket de lab).
 * Couleur : médaille obtenue (or, argent, bronze), client disponible, ou chantier (module sans lab).
 */
type Medal = { lab: string; metal: "or" | "argent" | "bronze" };
const W = 64; // largeur d'une case isométrique
const H = 32;
const COLS = 4;
const METAL: Record<string, string> = { or: "#d4a017", argent: "#9aa4ae", bronze: "#b06a33" };

function iso(col: number, row: number) {
  return { x: (col - row) * W, y: (col + row) * H };
}

function Building({ x, y, height, color, label }: { x: number; y: number; height: number; color: string; label: string }) {
  const top = `${x},${y - height} ${x + W / 2},${y + H / 2 - height} ${x},${y + H - height} ${x - W / 2},${y + H / 2 - height}`;
  const left = `${x - W / 2},${y + H / 2 - height} ${x},${y + H - height} ${x},${y + H} ${x - W / 2},${y + H / 2}`;
  const right = `${x + W / 2},${y + H / 2 - height} ${x},${y + H - height} ${x},${y + H} ${x + W / 2},${y + H / 2}`;
  return (
    <g>
      <title>{label}</title>
      <polygon points={left} fill={color} opacity={0.75} />
      <polygon points={right} fill={color} opacity={0.55} />
      <polygon points={top} fill={color} />
    </g>
  );
}

function City() {
  const [labs, setLabs] = useState<Lab[]>([]);
  const [medals, setMedals] = useState<Record<string, string>>({});
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => {
    api<Lab[]>("/labs").then(setLabs);
    api<{ medailles: Medal[] }>("/vitrine").then((v) => {
      const best: Record<string, string> = {};
      const rank = ["bronze", "argent", "or"];
      for (const m of v.medailles) if (!best[m.lab] || rank.indexOf(m.metal) > rank.indexOf(best[m.lab])) best[m.lab] = m.metal;
      setMedals(best);
    });
  }, []);

  const rows = Math.ceil(MODULES.length / COLS);
  const width = (COLS + rows) * W;
  const height = (COLS + rows) * H + 120;
  const offsetX = rows * W;
  const current = labs.find((l) => l.id === selected);

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <p className="label">Ville · carte des clients</p>
      <h1 className="mt-1 text-2xl font-semibold">Abidjan, quartier par quartier</h1>
      <p className="mt-1 text-sm text-muted">
        Chaque quartier est un module, chaque immeuble un client. Cliquez sur un immeuble pour ouvrir son ticket.
      </p>
      <div className="panel mt-6 overflow-x-auto p-4">
        <svg viewBox={`0 0 ${width} ${height}`} className="mx-auto h-auto w-full max-w-4xl" role="img" aria-label="Carte de la ville">
          {MODULES.map((module, index) => {
            const { x, y } = iso(index % COLS, Math.floor(index / COLS));
            const cx = x + offsetX;
            const cy = y + 80;
            const moduleLabs = labs.filter((l) => l.module === module.code);
            const ground = `${cx},${cy} ${cx + W},${cy + H} ${cx},${cy + 2 * H} ${cx - W},${cy + H}`;
            return (
              <g key={module.code}>
                <polygon points={ground} fill="var(--surface)" stroke="var(--border)" />
                {moduleLabs.length === 0 && (
                  <Building x={cx} y={cy + H / 2} height={10} color="var(--border)" label={`${module.label} : bientôt`} />
                )}
                {moduleLabs.map((lab, i) => {
                  const color = medals[lab.id] ? METAL[medals[lab.id]] : "var(--brand)";
                  return (
                    <g
                      key={lab.id}
                      role="button"
                      tabIndex={0}
                      aria-label={`${lab.ticket.client} : ${lab.titre}`}
                      className="cursor-pointer"
                      data-lab={lab.id}
                      onClick={() => setSelected(lab.id)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") setSelected(lab.id);
                      }}
                    >
                      <Building
                        x={cx + (i - (moduleLabs.length - 1) / 2) * (W / 2)}
                        y={cy + H / 2 - i * 4}
                        height={28 + 14 * (i % 3)}
                        color={color}
                        label={`${lab.ticket.client} (${module.label})`}
                      />
                    </g>
                  );
                })}
              </g>
            );
          })}
          {/* Noms des quartiers dessinés en dernier : jamais masqués par les immeubles voisins. */}
          {MODULES.map((module, index) => {
            const { x, y } = iso(index % COLS, Math.floor(index / COLS));
            return (
              <text
                key={module.code}
                x={x + offsetX}
                y={y + 80 + H + 4}
                textAnchor="middle"
                fontSize="11"
                fill="var(--foreground)"
                paintOrder="stroke"
                stroke="var(--surface)"
                strokeWidth="3"
              >
                {module.label}
              </text>
            );
          })}
        </svg>
      </div>
      <div className="mt-4 flex flex-wrap gap-4 text-xs text-muted">
        <span><span className="mr-1 inline-block h-3 w-3 bg-brand align-middle" />client à servir</span>
        {Object.entries(METAL).map(([k, c]) => (
          <span key={k}>
            <span className="mr-1 inline-block h-3 w-3 align-middle" style={{ background: c }} />
            {k}
          </span>
        ))}
        <span><span className="mr-1 inline-block h-3 w-3 bg-border align-middle" />chantier (bientôt)</span>
      </div>
      {current && (
        <div className="panel mt-6 p-5">
          <p className="label">
            {current.ticket.client} · {current.ticket.commune}
          </p>
          <p className="mt-1 font-medium">{current.titre}</p>
          <p className="mt-1 text-sm text-muted">
            {medals[current.id] ? `Résolu · médaille ${medals[current.id]}` : `${current.xp} XP à gagner`}
          </p>
          <Link href={`/labs/${current.id}`} className="btn-primary mt-3">
            Ouvrir le ticket
          </Link>
        </div>
      )}
    </div>
  );
}

export default function VillePage() {
  return (
    <RequireAuth>
      <City />
    </RequireAuth>
  );
}
