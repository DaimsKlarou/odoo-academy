"use client";

import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";

/** Terminal du poste de travail : journal du serveur Odoo du lab, rafraîchi toutes les 3 secondes. */
export function LabTerminal({ sessionId }: { sessionId: string }) {
  const [lines, setLines] = useState<string[]>([]);
  const [open, setOpen] = useState(true);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    const load = async () => {
      try {
        const result = await api<{ lines: string[] }>(`/labs/sessions/${sessionId}/logs?lines=200`);
        if (!cancelled) setLines(result.lines);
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

  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "end" });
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
        <div className="flex-1 overflow-y-auto px-4 py-2" role="log" aria-live="off">
          {lines.length === 0 && <p className="text-term-text/60">En attente des premières lignes…</p>}
          {lines.map((line, index) => (
            <p key={index} className={`whitespace-pre-wrap break-all ${tone(line)}`}>
              {line}
            </p>
          ))}
          <div ref={bottom} />
        </div>
      )}
    </section>
  );
}
