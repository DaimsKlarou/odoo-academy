"use client";

/**
 * Cours en diaporama : une diapositive de titre, une par intertitre « ## », puis une diapositive de fin.
 * Mise en forme visuelle automatique : pastille d'illustration selon le sujet, listes en cartes, étapes
 * en flux, rappel des différences entre versions, récapitulatif « À retenir » (rendu React, aucun HTML injecté).
 */
import type { ReactNode } from "react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { inline } from "@/components/lesson-content";

type Block = { kind: "p"; text: string } | { kind: "list"; items: string[] };
export type Slide = { title: string; blocks: Block[]; recap: boolean };

export function parseSlides(source: string): Slide[] {
  const slides: Slide[] = [];
  let current: Slide | null = null;
  let list: string[] = [];
  let para: string[] = [];
  const flush = () => {
    if (!current) return;
    if (para.length) current.blocks.push({ kind: "p", text: para.join(" ") });
    if (list.length) current.blocks.push({ kind: "list", items: list });
    para = [];
    list = [];
  };
  for (const raw of source.split("\n")) {
    const line = raw.trim();
    if (line.startsWith("## ")) {
      flush();
      const title = line.slice(3);
      current = { title, blocks: [], recap: /à retenir|a retenir|récapitul/i.test(title) };
      slides.push(current);
    } else if (!current) {
      continue; // texte avant le premier intertitre : ignoré
    } else if (line.startsWith("- ")) {
      if (para.length) flush();
      list.push(line.slice(2));
    } else if (line === "") {
      flush();
    } else if (list.length && raw.startsWith("  ")) {
      list[list.length - 1] += ` ${line}`;
    } else {
      if (list.length) flush();
      para.push(line);
    }
  }
  flush();
  return slides;
}

const ICONS: [RegExp, string][] = [
  [/retenir|récap/i, "✅"],
  [/version|17|18|19/i, "🔀"],
  [/sécurit|droit|accès|groupe|règle/i, "🛡️"],
  [/erreur|piège|bug|débog|traceback/i, "🐞"],
  [/base de données|postgres|table|index|sql/i, "🗄️"],
  [/api|json|http|route|contrôleur|requête/i, "🔌"],
  [/docker|serveur|déploi|production|proxy|sauvegarde/i, "🖥️"],
  [/test|recette|valid/i, "🧪"],
  [/facture|avoir|paiement|compta|écriture|taxe/i, "🧾"],
  [/stock|livraison|réception|entrepôt|inventaire/i, "📦"],
  [/vente|devis|commande|client/i, "🛒"],
  [/achat|fournisseur/i, "🏷️"],
  [/employé|contrat|congé|présence|paie|recrut/i, "👥"],
  [/contact|société|adresse|fiche/i, "📇"],
  [/modèle|champ|orm|python|classe/i, "🧩"],
  [/vue|xml|menu|owl|composant/i, "🎨"],
  [/projet|besoin|atelier|planning/i, "🗂️"],
];
const COLORS = ["#714b67", "#017e84", "#b45309", "#2563eb", "#7c3aed", "#0f766e"];

function iconFor(title: string, index: number): string {
  return ICONS.find(([re]) => re.test(title))?.[1] ?? ["💡", "📘", "🧭", "⚙️"][index % 4];
}

function isFlow(text: string): boolean {
  // Flux court de type « Devis → Commande → Facture » ; une phrase contenant un chemin de menu reste un texte.
  return text.length < 110 && !text.includes("**") && (text.match(/ (→|›) /g)?.length ?? 0) >= 2;
}

function isVersionNote(text: string): boolean {
  return /\b(odoo )?1[789]\b.*\b1[789]\b/i.test(text) && /(version|diff|depuis|à partir|en 1[789])/i.test(text);
}

function Flow({ text, color }: { text: string; color: string }) {
  const steps = text.split(/ (?:→|›) /);
  return (
    <ol className="my-4 flex flex-wrap items-center gap-2">
      {steps.map((step, i) => (
        <li key={i} className="flex items-center gap-2">
          <span className="rounded-xl border px-3 py-2 text-base font-semibold" style={{ borderColor: color, color }}>
            {inline(step)}
          </span>
          {i < steps.length - 1 && (
            <span aria-hidden className="text-xl text-muted">
              →
            </span>
          )}
        </li>
      ))}
    </ol>
  );
}

function Cards({ items, color }: { items: string[]; color: string }) {
  return (
    <ul className="mt-4 grid gap-3 sm:grid-cols-2">
      {items.map((item, i) => {
        const m = item.match(/^\*\*(.+?)\*\*\s*[:\-—]?\s*(.*)$/);
        return (
          <li key={i} className="flex gap-3 rounded-2xl border border-border bg-background/60 p-4">
            <span
              aria-hidden
              className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg font-mono text-sm font-bold text-white"
              style={{ background: color }}
            >
              {i + 1}
            </span>
            <span className="text-base leading-relaxed">
              {m ? (
                <>
                  <strong className="block text-lg">{inline(m[1])}</strong>
                  {inline(m[2])}
                </>
              ) : (
                inline(item)
              )}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

function SlideBody({ slide, index }: { slide: Slide; index: number }) {
  const color = COLORS[index % COLORS.length];
  const body: ReactNode[] = slide.blocks.map((block, i) => {
    if (block.kind === "list") {
      return slide.recap ? (
        <ul key={i} className="mt-4 space-y-3">
          {block.items.map((item, j) => (
            <li key={j} className="flex gap-3 rounded-2xl border border-ok/40 bg-ok/10 p-4 text-lg leading-relaxed">
              <span aria-hidden className="text-ok">
                ✓
              </span>
              <span>{inline(item)}</span>
            </li>
          ))}
        </ul>
      ) : (
        <Cards key={i} items={block.items} color={color} />
      );
    }
    if (isFlow(block.text)) return <Flow key={i} text={block.text} color={color} />;
    if (isVersionNote(block.text)) {
      return (
        <p key={i} className="mt-4 flex gap-3 rounded-2xl border border-accent/50 bg-accent/10 p-4 text-base leading-relaxed">
          <span aria-hidden>🔀</span>
          <span>{inline(block.text)}</span>
        </p>
      );
    }
    return (
      <p key={i} className="mt-4 text-xl leading-relaxed">
        {inline(block.text)}
      </p>
    );
  });
  return <>{body}</>;
}

type Props = {
  title: string;
  module: string;
  minutes: number;
  xp: number;
  source: string;
  alreadyRead: boolean;
  minSeconds: number;
  onFinish: () => void;
  finishLabel: string;
  busy: boolean;
  error: string | null;
};

export function LessonSlides({
  title,
  module,
  minutes,
  xp,
  source,
  alreadyRead,
  minSeconds,
  onFinish,
  finishLabel,
  busy,
  error,
}: Props) {
  const slides = useMemo(() => parseSlides(source), [source]);
  // 0 = titre, 1..n = intertitres, n+1 = fin.
  const last = slides.length + 1;
  const [index, setIndex] = useState(0);
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => setElapsed((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  const go = useCallback((to: number) => setIndex(Math.max(0, Math.min(last, to))), [last]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLElement && ["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName)) return;
      if (e.key === "ArrowRight") go(index + 1);
      if (e.key === "ArrowLeft") go(index - 1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, index]);

  const wait = alreadyRead ? 0 : Math.max(0, minSeconds - elapsed);
  const slide = index >= 1 && index <= slides.length ? slides[index - 1] : null;
  const color = COLORS[index % COLORS.length];

  return (
    <div className="mx-auto flex max-w-4xl flex-col px-4 py-6">
      <div className="flex items-center gap-3" role="progressbar" aria-valuemin={0} aria-valuemax={last} aria-valuenow={index}>
        <div className="h-2 flex-1 overflow-hidden rounded-full bg-border">
          <div
            className="h-full rounded-full bg-gradient-to-r from-[#714b67] to-[#017e84] transition-all"
            style={{ width: `${(100 * index) / last}%` }}
          />
        </div>
        <span className="font-mono text-xs text-muted">
          {index + 1} / {last + 1}
        </span>
      </div>

      <div id="lesson-content" className="panel mt-4 min-h-[60vh] overflow-hidden p-6 sm:p-10">
        {index === 0 && (
          <div className="flex min-h-[48vh] flex-col justify-center">
            <p className="label">
              {module} · {minutes} min · {xp} XP
            </p>
            <h1 className="mt-3 text-4xl leading-tight font-extrabold sm:text-5xl">{title}</h1>
            <ol className="mt-8 grid gap-2 sm:grid-cols-2">
              {slides.map((s, i) => (
                <li key={i}>
                  <button
                    type="button"
                    onClick={() => go(i + 1)}
                    className="flex w-full items-center gap-3 rounded-xl border border-border p-3 text-left text-base hover:border-brand"
                  >
                    <span aria-hidden className="text-2xl">
                      {iconFor(s.title, i)}
                    </span>
                    {s.title}
                  </button>
                </li>
              ))}
            </ol>
          </div>
        )}
        {slide && (
          <div>
            <div className="flex items-center gap-4">
              <span
                aria-hidden
                className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl text-3xl text-white shadow-lg"
                style={{ background: `linear-gradient(135deg, ${color}, #017e84)` }}
              >
                {iconFor(slide.title, index)}
              </span>
              <h2 className="text-3xl leading-tight font-bold sm:text-4xl">{slide.title}</h2>
            </div>
            <SlideBody slide={slide} index={index} />
          </div>
        )}
        {index === last && (
          <div className="flex min-h-[48vh] flex-col items-center justify-center text-center">
            <span aria-hidden className="text-6xl">
              🎓
            </span>
            <h2 className="mt-4 text-3xl font-bold">Cours terminé</h2>
            <p className="mt-2 max-w-md text-lg text-muted">
              Place aux exercices : ils vérifient ce que vous avez retenu et valident la leçon.
            </p>
            {error && <p className="mt-3 text-sm text-bad">{error}</p>}
            <button type="button" className="btn-primary mt-6 px-6 py-3 text-lg" disabled={wait > 0 || busy} onClick={onFinish}>
              {wait > 0 ? `Encore ${wait} s de lecture…` : busy ? "Un instant…" : finishLabel}
            </button>
            {wait > 0 && (
              <p className="mt-2 text-xs text-muted">Relisez les diapositives : les exercices s&apos;ouvrent après la lecture.</p>
            )}
          </div>
        )}
      </div>

      <div className="mt-4 flex items-center justify-between gap-3">
        <button type="button" className="btn-secondary" onClick={() => go(index - 1)} disabled={index === 0}>
          ← Précédent
        </button>
        <div className="hidden gap-1.5 sm:flex" aria-hidden>
          {Array.from({ length: last + 1 }, (_, i) => (
            <button
              key={i}
              type="button"
              tabIndex={-1}
              onClick={() => go(i)}
              className={`h-2.5 rounded-full transition-all ${i === index ? "w-6 bg-brand" : "w-2.5 bg-border hover:bg-muted"}`}
            />
          ))}
        </div>
        <button type="button" className="btn-primary" onClick={() => go(index + 1)} disabled={index === last}>
          Suivant →
        </button>
      </div>
    </div>
  );
}
