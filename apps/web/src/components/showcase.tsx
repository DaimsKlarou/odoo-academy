"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

/**
 * Vitrine de l'apprenant (médailles, trophées, certificats obtenus), affichée sur Campus.
 * Lit GET /vitrine ; appelé par app/campus/page.tsx (l'ancienne page /vitrine y renvoie, ancre #vitrine).
 */
export type Vitrine = {
  points: number;
  medailles: { lab: string; titre: string; odoo_version: string; metal: "bronze" | "argent" | "or" }[];
  trophees: { code: string; label: string; obtenu: boolean }[];
  certificats: { numero: string; grade_titre: string; mention: string }[];
  modules_valides: string[];
  lecons_validees: number;
};

const METAL: Record<string, string> = { or: "#d4a017", argent: "#9aa4ae", bronze: "#b06a33" };

function Medal({ metal }: { metal: string }) {
  return (
    <svg width="34" height="34" viewBox="0 0 36 36" aria-label={`Médaille ${metal}`} role="img" className="shrink-0">
      <circle cx="18" cy="18" r="15" fill={METAL[metal]} />
      <circle cx="18" cy="18" r="10" fill="none" stroke="#fff" strokeOpacity="0.6" />
    </svg>
  );
}

/** Sans `preset` : ma vitrine (GET /vitrine). Avec `preset` : la vitrine d'un autre membre (profil public). */
export function Showcase({ preset, title = "🏆 Ma vitrine" }: { preset?: Vitrine; title?: string } = {}) {
  const [loaded, setData] = useState<Vitrine | null>(null);
  const [failed, setFailed] = useState(false);
  const data = preset ?? loaded;
  useEffect(() => {
    if (preset) return;
    api<Vitrine>("/vitrine").then(
      (value) => {
        setData(value);
        // Arrivée par /campus#vitrine (ancienne page) : la section n'existe qu'après chargement, on y descend alors.
        // Le reste de Campus peut finir de charger juste après et décaler la section : on recale une fois.
        if (window.location.hash === "#vitrine") {
          const go = () => document.getElementById("vitrine")?.scrollIntoView({ block: "start" });
          requestAnimationFrame(go);
          setTimeout(go, 600);
        }
      },
      () => setFailed(true),
    );
  }, [preset]);

  const won = data?.trophees.filter((t) => t.obtenu) ?? [];
  const locked = data?.trophees.filter((t) => !t.obtenu) ?? [];

  return (
    <section id={preset ? undefined : "vitrine"} className="panel scroll-mt-20 p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-lg font-extrabold">{title}</h2>
        {data && (
          <p className="text-sm text-muted">
            {data.points} points · {data.medailles.length} médaille(s) · {won.length} trophée(s) ·{" "}
            {data.certificats.length} certificat(s)
          </p>
        )}
      </div>
      {!data && <p className="mt-3 text-sm text-muted">{failed ? "Vitrine indisponible pour le moment." : "Chargement…"}</p>}

      {data && (
        <div className="mt-5 grid gap-6 lg:grid-cols-2">
          <div>
            <p className="label">Certificats obtenus</p>
            {data.certificats.length === 0 ? (
              <p className="mt-2 text-sm text-muted">{preset ? "Pas encore de certificat." : "Réussissez un entretien de grade pour obtenir votre premier certificat."}</p>
            ) : (
              <ul className="mt-2 space-y-2">
                {data.certificats.map((c) => (
                  <li key={c.numero}>
                    <Link
                      href={preset ? `/verifier/${c.numero}` : `/certificats/${c.numero}`}
                      className="flex items-center gap-3 rounded-xl border border-accent/50 bg-accent/10 p-3 hover:border-brand"
                    >
                      <span aria-hidden className="text-2xl">
                        🎓
                      </span>
                      <span className="min-w-0 text-sm">
                        <span className="block font-semibold">{c.grade_titre}</span>
                        <span className="text-muted">
                          Mention {c.mention} · {c.numero}
                        </span>
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}

            <p className="label mt-6">Médailles</p>
            {data.medailles.length === 0 ? (
              <p className="mt-2 text-sm text-muted">{preset ? "Pas encore de médaille." : "Résolvez un ticket de lab pour gagner une médaille."}</p>
            ) : (
              <ul className="mt-2 grid gap-2 sm:grid-cols-2">
                {data.medailles.map((m) => (
                  <li key={`${m.lab}-${m.odoo_version}`} className="flex items-center gap-3 rounded-xl border border-border p-2.5">
                    <Medal metal={m.metal} />
                    <span className="min-w-0 text-sm">
                      <span className="block truncate font-medium">{m.titre}</span>
                      <span className="text-muted">
                        {m.metal} · Odoo {m.odoo_version}
                      </span>
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div>
            <p className="label">Trophées</p>
            <ul className="mt-2 flex flex-wrap gap-2">
              {won.map((t) => (
                <li key={t.code} className="rounded-full border border-accent bg-accent/10 px-3 py-1 text-sm font-medium">
                  🏆 {t.label}
                </li>
              ))}
              {locked.map((t) => (
                <li key={t.code} className="rounded-full border border-border px-3 py-1 text-sm text-muted opacity-60">
                  ○ {t.label}
                </li>
              ))}
            </ul>
            <p className="mt-6 text-sm text-muted">
              {data.lecons_validees} leçon(s) et {data.modules_valides.length} module(s) validés.
            </p>
          </div>
        </div>
      )}
    </section>
  );
}
