"use client";

/**
 * Écran d'accueil de la connexion et de l'inscription : héros sombre à gauche (promesse, points forts, schéma
 * animé d'un flux Odoo), formulaire à droite. Plein écran : il recouvre l'en-tête et le rail de navigation.
 */
import Link from "next/link";
import { useState } from "react";

const POINTS = [
  "13 modules Odoo de bout en bout, de la configuration au code",
  "De vraies instances Odoo à dépanner, corrigées automatiquement",
  "Progression, classement et certificats vérifiables",
];

const FLOW: { label: string; x: number; y: number }[] = [
  { label: "Devis", x: 40, y: 120 },
  { label: "Commande", x: 150, y: 60 },
  { label: "Livraison", x: 280, y: 130 },
  { label: "Facture", x: 400, y: 50 },
  { label: "Paiement", x: 520, y: 110 },
];
const FLOW_PATH = "M40 120 L150 60 L280 130 L400 50 L520 110";

function FlowArt() {
  return (
    <svg viewBox="0 0 560 200" className="mt-10 w-full max-w-xl" role="img" aria-label="Schéma d'un flux de vente Odoo">
      <defs>
        <linearGradient id="auth-line" x1="0" x2="1">
          <stop offset="0" stopColor="#c4a1ba" />
          <stop offset="1" stopColor="#2dd4bf" />
        </linearGradient>
      </defs>
      <path d={FLOW_PATH} fill="none" stroke="url(#auth-line)" strokeWidth="2" opacity=".7" />
      {FLOW.map((node, i) => {
        const color = i % 2 ? "#2dd4bf" : "#c4a1ba";
        return (
          <g key={node.label}>
            <circle cx={node.x} cy={node.y} r="13" fill="#0f172a" stroke={color} strokeWidth="2.5" />
            <circle cx={node.x} cy={node.y} r="4" fill={color}>
              <animate attributeName="opacity" values="1;.25;1" dur="2.6s" begin={`${i * 0.5}s`} repeatCount="indefinite" />
            </circle>
            <text x={node.x} y={node.y + 34} textAnchor="middle" fontSize="12" fill="#94a3b8">
              {node.label}
            </text>
          </g>
        );
      })}
      <circle r="5" fill="#fbbf24">
        <animateMotion dur="7s" repeatCount="indefinite" path={FLOW_PATH} />
      </circle>
    </svg>
  );
}

export function PasswordField({
  label,
  name,
  autoComplete,
  minLength,
  hint,
  action,
}: {
  label: string;
  name: string;
  autoComplete: string;
  minLength?: number;
  hint?: string;
  action?: React.ReactNode;
}) {
  const [visible, setVisible] = useState(false);
  return (
    <label className="block">
      <span className="flex items-center justify-between text-sm font-semibold">
        {label}
        {action}
      </span>
      <span className="relative mt-1 block">
        <input
          name={name}
          type={visible ? "text" : "password"}
          required
          minLength={minLength}
          maxLength={128}
          autoComplete={autoComplete}
          className="field !mt-0 pr-12"
        />
        <button
          type="button"
          onClick={() => setVisible((v) => !v)}
          aria-label={visible ? "Masquer le mot de passe" : "Afficher le mot de passe"}
          className="absolute inset-y-0 right-0 flex w-11 items-center justify-center text-muted hover:text-foreground"
        >
          {visible ? "🙈" : "👁"}
        </button>
      </span>
      {hint && <span className="mt-1 block text-xs text-muted">{hint}</span>}
    </label>
  );
}

export function AuthShell({
  active,
  next,
  title,
  subtitle,
  children,
}: {
  active: "connexion" | "inscription";
  next: string;
  title: string;
  subtitle: string;
  children: React.ReactNode;
}) {
  const suffix = `?suite=${encodeURIComponent(next)}`;
  const tab = (name: "connexion" | "inscription", label: string) => (
    <Link
      href={`/${name}${suffix}`}
      role="tab"
      aria-selected={active === name}
      className={`rounded-xl py-2.5 ${active === name ? "bg-background shadow-sm" : "text-muted hover:text-foreground"}`}
    >
      {label}
    </Link>
  );
  return (
    <div className="fixed inset-0 z-50 grid overflow-y-auto bg-background lg:grid-cols-2">
      <section className="relative hidden flex-col justify-between overflow-hidden bg-gradient-to-br from-[#020617] via-[#1b1330] to-[#0b3b40] p-12 text-slate-100 lg:flex">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 opacity-30 [background-image:radial-gradient(#94a3b8_1px,transparent_1px)] [background-size:22px_22px]"
        />
        <div className="relative">
          <Link href="/" className="flex items-center gap-3 text-xl font-extrabold">
            <span
              aria-hidden
              className="inline-flex h-10 w-10 items-end justify-center gap-0.5 rounded-xl bg-gradient-to-br from-[#714b67] to-[#017e84] p-2"
            >
              <span className="h-2 w-1 rounded-sm bg-white" />
              <span className="h-3.5 w-1 rounded-sm bg-white" />
              <span className="h-5 w-1 rounded-sm bg-amber-300" />
            </span>
            Odoo Academy
          </Link>
          <p className="mt-16 font-mono text-xs tracking-[0.25em] text-[#c4a1ba]">CAMPUS · ABIDJAN</p>
          <h2 className="mt-4 text-5xl leading-[1.08] font-extrabold">
            Devenez expert Odoo en dépannant toute une ville.
          </h2>
          <p className="mt-6 max-w-lg text-lg text-slate-300">
            Des cours en diaporama, de vrais clients à aider dans de vraies instances Odoo, et une montagne
            d&apos;aventure à gravir. Montez en grade, de stagiaire à responsable SI.
          </p>
          <ul className="mt-8 space-y-3">
            {POINTS.map((p) => (
              <li key={p} className="flex gap-3 text-slate-200">
                <span aria-hidden className="text-teal-300">
                  ✓
                </span>
                {p}
              </li>
            ))}
          </ul>
          <FlowArt />
          <Link
            href="/demo"
            className="mt-8 inline-flex items-center gap-2 rounded-xl border border-white/30 px-5 py-3 font-semibold hover:bg-white/10"
          >
            Visiter la ville sans compte →
          </Link>
        </div>
        <p className="relative mt-10 text-sm text-slate-400">© Odoo Academy · Formation aux métiers d&apos;Odoo</p>
      </section>

      <section className="flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-md">
          <div
            className="grid grid-cols-2 gap-1 rounded-2xl border border-border bg-surface p-1 text-center text-sm font-semibold"
            role="tablist"
          >
            {tab("connexion", "Connexion")}
            {tab("inscription", "Inscription")}
          </div>
          <h1 className="mt-10 text-4xl font-extrabold">{title}</h1>
          <p className="mt-2 text-muted">{subtitle}</p>
          {children}
          <p className="mt-8 text-center text-xs text-muted">
            Vos mots de passe sont chiffrés et ne sont jamais visibles, même par l&apos;équipe.
          </p>
        </div>
      </section>
    </div>
  );
}
