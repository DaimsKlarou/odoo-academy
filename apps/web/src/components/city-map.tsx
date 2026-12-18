"use client";

/**
 * Carte d'Abidjan en vue isométrique 2.5D (SVG, sans bibliothèque 3D) : un quartier par module Odoo, des immeubles
 * générés de façon déterministe, des épingles colorées pour les labs (urgent, incident, projet, résolu, verrouillé),
 * zoom et déplacement à la souris, mini-carte et ambiance jour/nuit d'après l'heure d'Abidjan.
 * Appelé par app/ville/page.tsx (données réelles) et app/demo/page.tsx (visite sans compte, données fixes).
 */
import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { moduleLabel } from "@/lib/modules";

export type CityLab = { id: string; module: string; titre: string; priorite: "P1" | "P2" | "P3"; xp: number };

type District = { module: string; name: string; subtitle: string; hue: string };

const DISTRICTS: District[] = [
  { module: "siteweb", name: "Songon", subtitle: "Périurbain ouest", hue: "#0ea5a4" },
  { module: "employes", name: "Yopougon", subtitle: "Résidentiel", hue: "#0ea5a4" },
  { module: "presence", name: "Attécoubé", subtitle: "Résidentiel populaire", hue: "#0ea5a4" },
  { module: "crm", name: "Adjamé", subtitle: "Commerce", hue: "#2f7bf5" },
  { module: "recrutement", name: "Cocody-Riviera", subtitle: "Résidentiel", hue: "#0ea5a4" },
  { module: "conges", name: "Abobo", subtitle: "Résidentiel très dense", hue: "#0ea5a4" },
  { module: "compta", name: "Plateau", subtitle: "Affaires", hue: "#8b5cf6" },
  { module: "contacts", name: "Cocody", subtitle: "Universités", hue: "#2f7bf5" },
  { module: "paie", name: "Port-Bouët", subtitle: "Aéroport", hue: "#0ea5a4" },
  { module: "achats", name: "Treichville", subtitle: "Port", hue: "#e0a100" },
  { module: "ventes", name: "Marcory", subtitle: "Commercial et résidentiel", hue: "#2f7bf5" },
  { module: "fabrication", name: "Koumassi", subtitle: "Résidentiel et industriel", hue: "#14a36b" },
  { module: "inventaire", name: "Vridi", subtitle: "Zone industrielle et portuaire", hue: "#14a36b" },
  { module: "pos", name: "Bingerville", subtitle: "Commerces et marchés", hue: "#2f7bf5" },
];

const COLS = 5;
const TW = 128; // demi-largeur d'une case isométrique
const TH = 64;
const PITCH = 1.3; // espacement entre quartiers : les étiquettes ne se chevauchent pas
const PIN: Record<string, string> = {
  P1: "#ef4444",
  P2: "#f59e0b",
  P3: "#3b82f6",
  resolu: "#22c55e",
  verrouille: "#64748b",
};

function iso(col: number, row: number) {
  return { x: (col - row) * TW * PITCH, y: (col + row) * TH * PITCH };
}

function rng(seed: string) {
  let h = 1779033703;
  for (let i = 0; i < seed.length; i++) h = Math.imul(h ^ seed.charCodeAt(i), 3432918353);
  return () => {
    h = Math.imul(h ^ (h >>> 16), 2246822507);
    h = Math.imul(h ^ (h >>> 13), 3266489909);
    h ^= h >>> 16;
    return (h >>> 0) / 4294967296;
  };
}

type Box = { x: number; y: number; w: number; h: number };

function buildings(code: string, cx: number, cy: number): Box[] {
  const rand = rng(code);
  const boxes: Box[] = [];
  for (let i = 0; i < 9; i++) {
    const u = rand() * 1.5 - 0.75;
    const v = rand() * 1.5 - 0.75;
    boxes.push({
      x: cx + (u - v) * TW * 0.56,
      y: cy + (u + v) * TH * 0.56,
      w: 15 + rand() * 12,
      h: 14 + Math.pow(rand(), 1.6) * 62,
    });
  }
  return boxes.sort((a, b) => a.y - b.y);
}

function Block({ box, shade, night, lit }: { box: Box; shade: string; night: boolean; lit: boolean }) {
  const { x, y, w, h } = box;
  const dy = w / 2;
  const top = `${x},${y - h} ${x + w},${y - h + dy} ${x},${y - h + 2 * dy} ${x - w},${y - h + dy}`;
  const left = `${x - w},${y - h + dy} ${x},${y - h + 2 * dy} ${x},${y + 2 * dy} ${x - w},${y + dy}`;
  const right = `${x + w},${y - h + dy} ${x},${y - h + 2 * dy} ${x},${y + 2 * dy} ${x + w},${y + dy}`;
  return (
    <g>
      <polygon points={left} fill={shade} opacity={night ? 0.55 : 0.78} />
      <polygon points={right} fill={shade} opacity={night ? 0.38 : 0.55} />
      <polygon points={top} fill={shade} opacity={night ? 0.8 : 1} />
      {night && lit && (
        <>
          <rect x={x + 4} y={y - h * 0.55} width="4" height="5" fill="#fde68a" opacity=".9" />
          <rect x={x - 9} y={y - h * 0.3} width="4" height="5" fill="#fde68a" opacity=".75" />
        </>
      )}
    </g>
  );
}

function abidjanClock(now: Date) {
  const parts = new Intl.DateTimeFormat("fr-FR", {
    timeZone: "Africa/Abidjan",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).formatToParts(now);
  const hour = Number(parts.find((p) => p.type === "hour")?.value ?? 12);
  const minute = parts.find((p) => p.type === "minute")?.value ?? "00";
  return { hour, label: `${String(hour).padStart(2, "0")}:${minute}` };
}

export function CityMap({ labs, solved, demo = false }: { labs: CityLab[]; solved: Set<string>; demo?: boolean }) {
  const [now, setNow] = useState(() => new Date());
  const [view, setView] = useState({ x: 0, y: 0, z: 1 });
  const [selected, setSelected] = useState<string | null>(null);
  const drag = useRef<{ x: number; y: number; vx: number; vy: number } | null>(null);

  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 30000);
    return () => clearInterval(timer);
  }, []);

  const { hour, label } = abidjanClock(now);
  const night = hour >= 19 || hour < 6;
  const rainy = now.getUTCDate() % 3 === 0;
  const temp = night ? 25 : 31;

  const layout = useMemo(
    () =>
      DISTRICTS.map((d, i) => {
        const col = i % COLS;
        const row = Math.floor(i / COLS);
        const c = iso(col, row);
        return { ...d, col, row, cx: c.x, cy: c.y, boxes: buildings(d.module, c.x, c.y + TH * 0.3) };
      }),
    [],
  );
  const bounds = useMemo(() => {
    const xs = layout.map((d) => d.cx);
    const ys = layout.map((d) => d.cy);
    return {
      minX: Math.min(...xs) - TW - 40,
      maxX: Math.max(...xs) + TW + 40,
      minY: Math.min(...ys) - 190,
      maxY: Math.max(...ys) + TH * 2 + 60,
    };
  }, [layout]);
  const width = bounds.maxX - bounds.minX;
  const height = bounds.maxY - bounds.minY;

  const stateOf = (module: string) => {
    const own = labs.filter((l) => l.module === module);
    if (own.length === 0) return "verrouille";
    if (own.every((l) => solved.has(l.id))) return "resolu";
    const open = own.filter((l) => !solved.has(l.id));
    return open.some((l) => l.priorite === "P1") ? "P1" : open.some((l) => l.priorite === "P2") ? "P2" : "P3";
  };

  const picked = layout.find((d) => d.module === selected) ?? null;
  const pickedLabs = picked ? labs.filter((l) => l.module === picked.module) : [];

  function zoom(delta: number) {
    setView((v) => ({ ...v, z: Math.min(2.4, Math.max(0.5, +(v.z + delta).toFixed(2))) }));
  }

  return (
    <div
      className="relative h-[calc(100vh-57px)] min-h-[520px] overflow-hidden"
      style={{ background: night ? "#050b18" : "#bfe3f5" }}
    >
      <div
        className="absolute inset-0 cursor-grab touch-none active:cursor-grabbing"
        onPointerDown={(e) => {
          drag.current = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y };
          e.currentTarget.setPointerCapture(e.pointerId);
        }}
        onPointerMove={(e) => {
          const d = drag.current;
          if (d) setView((v) => ({ ...v, x: d.vx + e.clientX - d.x, y: d.vy + e.clientY - d.y }));
        }}
        onPointerUp={() => (drag.current = null)}
        onWheel={(e) => zoom(e.deltaY < 0 ? 0.1 : -0.1)}
      >
        <svg
          viewBox={`${bounds.minX} ${bounds.minY} ${width} ${height}`}
          className="h-full w-full"
          role="img"
          aria-label="Carte isométrique d'Abidjan"
        >
          <defs>
            <linearGradient id="lagoon" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor={night ? "#0b1d3a" : "#5fb4e6"} />
              <stop offset="1" stopColor={night ? "#071228" : "#3b94cc"} />
            </linearGradient>
            <pattern id="rain" width="40" height="60" patternUnits="userSpaceOnUse" patternTransform="rotate(18)">
              <line x1="10" y1="0" x2="10" y2="16" stroke="#cbd5e1" strokeWidth="1.4" opacity=".45" />
              <line x1="28" y1="30" x2="28" y2="44" stroke="#cbd5e1" strokeWidth="1.4" opacity=".35" />
            </pattern>
          </defs>
          <g
            transform={`translate(${view.x} ${view.y}) scale(${view.z})`}
            style={{ transformOrigin: `${bounds.minX + width / 2}px ${bounds.minY + height / 2}px` }}
          >
            <rect
              x={bounds.minX - 600}
              y={bounds.minY - 400}
              width={width + 1200}
              height={height + 800}
              fill={night ? "#0a1422" : "#d6ecd0"}
            />
            <polygon
              points={`${bounds.minX - 400},${bounds.maxY - 150} ${bounds.minX + width * 0.52},${bounds.maxY - 250} ${bounds.minX + width * 0.6},${bounds.maxY + 400} ${bounds.minX - 400},${bounds.maxY + 400}`}
              fill="url(#lagoon)"
            />
            {layout.map((d) => {
              const state = stateOf(d.module);
              const tile = `${d.cx},${d.cy} ${d.cx + TW - 8},${d.cy + TH - 4} ${d.cx},${d.cy + 2 * TH - 8} ${d.cx - TW + 8},${d.cy + TH - 4}`;
              const isSel = selected === d.module;
              const districtLabs = labs.filter((l) => l.module === d.module);
              return (
                <g key={d.module} className="cursor-pointer" onClick={() => setSelected(isSel ? null : d.module)}>
                  <polygon
                    points={tile}
                    fill={night ? "#101a2b" : "#e7e5df"}
                    stroke={isSel ? "#fbbf24" : night ? "#1e293b" : "#a8a29e"}
                    strokeWidth={isSel ? 4 : 2}
                  />
                  {d.boxes.map((b, i) => (
                    <Block
                      key={i}
                      box={b}
                      shade={state === "verrouille" ? "#64748b" : d.hue}
                      night={night}
                      lit={i % 2 === 0 && state !== "verrouille"}
                    />
                  ))}
                  {districtLabs.map((l, i) => (
                    <g key={l.id} transform={`translate(${d.cx + (i - (districtLabs.length - 1) / 2) * 34} ${d.cy - 28})`}>
                      <circle r="12" fill={solved.has(l.id) ? PIN.resolu : PIN[l.priorite]} stroke="#fff" strokeWidth="3" />
                      <circle r="3.5" fill="#fff" />
                    </g>
                  ))}
                  <g transform={`translate(${d.cx} ${d.cy - 88})`}>
                    <rect
                      x="-86"
                      y="-26"
                      width="172"
                      height="52"
                      rx="12"
                      fill={night ? "#0f172a" : "#fff"}
                      stroke={state === "verrouille" ? "#64748b" : d.hue}
                      strokeWidth="3"
                      opacity=".96"
                    />
                    <text y="-4" textAnchor="middle" fontSize="16" fontWeight="800" fill={night ? "#f1f5f9" : "#0f172a"}>
                      {state === "verrouille" ? "🔒 " : ""}
                      {d.name}
                    </text>
                    <text y="15" textAnchor="middle" fontSize="11" fill={night ? "#94a3b8" : "#475569"}>
                      {d.subtitle.length > 26 ? `${d.subtitle.slice(0, 25)}…` : d.subtitle}
                    </text>
                  </g>
                </g>
              );
            })}
          </g>
          {rainy && (
            <rect x={bounds.minX} y={bounds.minY} width={width} height={height} fill="url(#rain)" pointerEvents="none" />
          )}
        </svg>
      </div>

      <div className="pointer-events-none absolute top-4 left-4 flex flex-col gap-3">
        <div className="panel pointer-events-auto max-w-sm px-4 py-3">
          <p className="label">{demo ? "Visite de démonstration · Abidjan" : "Mode ville · Abidjan"}</p>
          <p className="mt-1 text-lg font-extrabold">
            {demo ? "Découvrez la ville" : `${solved.size} mission(s) résolue(s)`}
          </p>
        </div>
        <div className="panel pointer-events-auto flex items-center gap-3 px-4 py-3">
          <span aria-hidden className="text-3xl">
            {night ? (rainy ? "⛈️" : "🌙") : rainy ? "🌦️" : "☀️"}
          </span>
          <span>
            <span className="block text-2xl font-extrabold">{label}</span>
            <span className="text-sm text-muted">
              {night ? "Nuit" : "Jour"} · {rainy ? "pluie" : "dégagé"} · {temp} °C
            </span>
          </span>
          <span className="rounded-full bg-teal/15 px-2.5 py-0.5 text-xs font-semibold text-teal">● Heure d&apos;Abidjan</span>
        </div>
      </div>

      <div className="absolute top-4 right-4 flex gap-2">
        <button type="button" className="btn-secondary" onClick={() => zoom(0.15)} aria-label="Zoom avant">
          +
        </button>
        <button type="button" className="btn-secondary" onClick={() => zoom(-0.15)} aria-label="Zoom arrière">
          −
        </button>
        <button type="button" className="btn-secondary" onClick={() => setView({ x: 0, y: 0, z: 1 })}>
          Recentrer
        </button>
      </div>

      <div
        className={`panel absolute left-4 flex flex-wrap items-center gap-4 px-4 py-2 text-sm ${demo ? "bottom-24" : "bottom-4"}`}
      >
        {[
          ["Incident urgent", PIN.P1],
          ["Incident", PIN.P2],
          ["Projet", PIN.P3],
          ["Résolu", PIN.resolu],
          ["Verrouillé", PIN.verrouille],
        ].map(([name, color]) => (
          <span key={name} className="flex items-center gap-1.5">
            <span className="inline-block h-3 w-3 rounded-full" style={{ background: color }} />
            {name}
          </span>
        ))}
      </div>

      <svg
        viewBox={`${bounds.minX} ${bounds.minY} ${width} ${height}`}
        className="pointer-events-none absolute right-4 bottom-4 hidden h-32 w-48 rounded-xl border border-border bg-surface/90 p-1 sm:block"
        aria-hidden
      >
        {layout.map((d) => (
          <polygon
            key={d.module}
            points={`${d.cx},${d.cy} ${d.cx + TW},${d.cy + TH} ${d.cx},${d.cy + 2 * TH} ${d.cx - TW},${d.cy + TH}`}
            fill={selected === d.module ? "#fbbf24" : d.hue}
            opacity=".85"
          />
        ))}
      </svg>

      {picked && (
        <aside className="panel absolute top-24 right-4 w-80 max-w-[calc(100%-2rem)] p-5">
          <button type="button" className="float-right text-muted" onClick={() => setSelected(null)} aria-label="Fermer">
            ✕
          </button>
          <p className="label">{picked.subtitle}</p>
          <h2 className="mt-1 text-2xl font-extrabold">{picked.name}</h2>
          <p className="mt-1 text-sm text-muted">Module Odoo : {moduleLabel(picked.module)}</p>
          {pickedLabs.length === 0 ? (
            <p className="mt-4 rounded-xl bg-border/50 p-3 text-sm">🔒 Les missions de ce quartier arrivent bientôt.</p>
          ) : (
            <ul className="mt-4 space-y-2">
              {pickedLabs.map((l) => (
                <li key={l.id}>
                  <Link
                    href={demo ? "/inscription" : `/labs/${l.id}`}
                    target={demo ? undefined : "_blank"}
                    rel={demo ? undefined : "noopener"}
                    className="flex items-center gap-3 rounded-xl border border-border p-3 hover:border-brand"
                  >
                    <span
                      className="h-3 w-3 shrink-0 rounded-full"
                      style={{ background: solved.has(l.id) ? PIN.resolu : PIN[l.priorite] }}
                    />
                    <span className="flex-1 text-sm font-semibold">{l.titre}</span>
                    <span className="font-mono text-xs text-muted">{l.xp} XP</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
          {demo && <p className="mt-3 text-xs text-muted">Créez un compte pour démarrer cette mission.</p>}
        </aside>
      )}

      {demo && (
        <div className="panel absolute bottom-4 left-1/2 flex w-max max-w-[calc(100%-2rem)] -translate-x-1/2 flex-wrap items-center justify-center gap-3 px-5 py-2.5 text-sm">
          <span>
            Visite de démo : <strong className="text-accent">rien n&apos;est enregistré.</strong>
          </span>
          <Link href="/inscription" className="btn-primary text-sm">
            Créer un compte
          </Link>
          <Link href="/connexion" className="text-brand underline">
            Quitter
          </Link>
        </div>
      )}
    </div>
  );
}
