"use client";

import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";

/** Terminal du poste de travail : journal du serveur Odoo du lab, rafraîchi toutes les 3 secondes. */
export function LabTerminal({ sessionId, defaultOpen = true }: { sessionId: string; defaultOpen?: boolean }) {
  const [lines, setLines] = useState<string[]>([]);
  const [open, setOpen] = useState(defaultOpen);
  const box = useRef<HTMLDivElement>(null);
  const stick = useRef(true); // suivre les nouvelles lignes tant que l'on est en bas du journal
  const last = useRef("");

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    const load = async () => {
      try {
        const result = await api<{ lines: string[] }>(`/labs/sessions/${sessionId}/logs?lines=200`);
        // Aucune mise à jour si le journal n'a pas changé : pas de rendu ni de défilement inutiles.
        const signature = `${result.lines.length}|${result.lines[result.lines.length - 1] ?? ""}`;
        if (!cancelled && signature !== last.current) {
          last.current = signature;
          setLines(result.lines);
        }
      } catch {
        // Lab arrêté ou réseau momentanément indisponible : on réessaie au prochain tour.
      }
    };
    load();
    const timer = setInterval(load, 3000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [sessionId, open]);

  // Défilement limité au journal (jamais la page) et seulement si l'on n'a pas remonté pour lire.
  useEffect(() => {
    const element = box.current;
    if (element && stick.current) element.scrollTop = element.scrollHeight;
  }, [lines]);

  const tone = (line: string) =>
    / (ERROR|CRITICAL) /.test(line) ? "text-term-error" : / WARNING /.test(line) ? "text-accent" : "text-term-text";

  return (
    <section className={`border-t border-border bg-term-bg font-mono text-xs ${open ? "h-[248px]" : "h-9"} flex flex-col`}>
      <div className="flex items-center justify-between border-b border-white/10 px-4 py-2 text-term-text">
        <span>
          <span className="text-term-ok">●</span> Journal du serveur Odoo
        </span>
        <button type="button" className="text-term-text/70 hover:text-term-text" onClick={() => setOpen(!open)}>
          {open ? "Réduire" : "Afficher"}
        </button>
      </div>
      {open && (
        <div
          ref={box}
          className="flex-1 overflow-y-auto overscroll-contain px-4 py-2"
          role="log"
          aria-live="off"
          onScroll={(e) => {
            const el = e.currentTarget;
            stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 24;
          }}
        >
          {lines.length === 0 && <p className="text-term-text/60">En attente des premières lignes…</p>}
          {lines.map((line, index) => (
            <p key={index} className={`whitespace-pre-wrap break-all ${tone(line)}`}>
              {line}
            </p>
          ))}
        </div>
      )}
    </section>
  );
}
