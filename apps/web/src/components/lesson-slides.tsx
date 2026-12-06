"use client";

/**
 * Cours en diaporama : une diapositive de titre, une par intertitre « ## », puis une diapositive de fin.
 * Mise en forme visuelle automatique : icône selon le sujet, listes en cartes, étapes numérotées, flux,
 * rappel des différences entre versions, et encadrés pédagogiques repérés par le début de l'intertitre :
 *   « Bonne pratique … » (vert), « Erreur à éviter … » (rouge), « Au client … » (violet : le discours à tenir),
 *   « À retenir » (récapitulatif). Rendu React pur : aucun HTML injecté.
 */
import {
  ArchiveBoxIcon,
  ArrowPathIcon,
  ArrowsRightLeftIcon,
  BeakerIcon,
  BookOpenIcon,
  ChatBubbleBottomCenterTextIcon,
  CheckBadgeIcon,
  CheckCircleIcon,
  CircleStackIcon,
  ClipboardDocumentListIcon,
  CodeBracketIcon,
  Cog6ToothIcon,
  ExclamationTriangleIcon,
  IdentificationIcon,
  LightBulbIcon,
  PaintBrushIcon,
  PuzzlePieceIcon,
  ReceiptPercentIcon,
  ServerStackIcon,
  ShieldCheckIcon,
  ShoppingBagIcon,
  ShoppingCartIcon,
  UsersIcon,
} from "@heroicons/react/24/outline";
import type { ComponentType, ReactNode, SVGProps } from "react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { inline } from "@/components/lesson-content";

type Icon = ComponentType<SVGProps<SVGSVGElement>>;
type Block = { kind: "p"; text: string } | { kind: "list"; items: string[] } | { kind: "steps"; items: string[] };
type Kind = "normal" | "recap" | "practice" | "mistake" | "client";
export type Slide = { title: string; blocks: Block[]; kind: Kind };

function kindOf(title: string): Kind {
  if (/^(à retenir|a retenir|récapitul)/i.test(title)) return "recap";
  if (/^bonnes? pratiques?/i.test(title)) return "practice";
  if (/^(erreurs?|pièges?)(\s|$)/i.test(title)) return "mistake";
  if (/^(au client|expliquer au client|comment l['’]expliquer|discours client)/i.test(title)) return "client";
  return "normal";
}

export function parseSlides(source: string): Slide[] {
  const slides: Slide[] = [];
  let current: Slide | null = null;
  let list: string[] = [];
  let steps: string[] = [];
  let para: string[] = [];
  const flush = () => {
    if (!current) return;
    if (para.length) current.blocks.push({ kind: "p", text: para.join(" ") });
    if (list.length) current.blocks.push({ kind: "list", items: list });
    if (steps.length) current.blocks.push({ kind: "steps", items: steps });
    para = [];
    list = [];
    steps = [];
  };
  for (const raw of source.split("\n")) {
    const line = raw.trim();
    const ordered = line.match(/^\d+[.)]\s+(.*)$/);
    if (line.startsWith("## ")) {
      flush();
      const title = line.slice(3);
      current = { title, blocks: [], kind: kindOf(title) };
      slides.push(current);
    } else if (!current) {
      continue; // texte avant le premier intertitre : ignoré
    } else if (line.startsWith("- ")) {
      if (para.length || steps.length) flush();
      list.push(line.slice(2));
    } else if (ordered) {
      if (para.length || list.length) flush();
      steps.push(ordered[1]);
    } else if (line === "") {
      flush();
    } else if ((list.length || steps.length) && raw.startsWith("  ")) {
      if (steps.length) steps[steps.length - 1] += ` ${line}`;
      else list[list.length - 1] += ` ${line}`;
    } else {
      if (list.length || steps.length) flush();
      para.push(line);
    }
  }
  flush();
  return slides;
}

const ICONS: [RegExp, string][] = [
  [/retenir|récap/i, "CheckBadgeIcon"],
  [/version|17|18|19/i, "ArrowsRightLeftIcon"],
  [/sécurit|droit|accès|groupe|règle/i, "ShieldCheckIcon"],
  [/erreur|piège|bug|débog|traceback/i, "ExclamationTriangleIcon"],
  [/base de données|postgres|table|index|sql/i, "CircleStackIcon"],
  [/api|json|http|contrôleur|requête/i, "CodeBracketIcon"],
  [/docker|serveur|déploi|production|proxy|sauvegarde/i, "ServerStackIcon"],
  [/test|recette|valid/i, "BeakerIcon"],
  [/réapprovision|route|flux|livraison directe|cycle/i, "ArrowPathIcon"],
  [/facture|avoir|paiement|compta|écriture|taxe/i, "ReceiptPercentIcon"],
  [/stock|entrepôt|inventaire|emplacement|réception/i, "ArchiveBoxIcon"],
  [/vente|devis|commande|client/i, "ShoppingCartIcon"],
  [/achat|fournisseur/i, "ShoppingBagIcon"],
  [/employé|contrat|congé|présence|paie|recrut/i, "UsersIcon"],
  [/contact|société|adresse|fiche/i, "IdentificationIcon"],
  [/modèle|champ|orm|python|classe/i, "PuzzlePieceIcon"],
  [/vue|xml|menu|owl|composant/i, "PaintBrushIcon"],
  [/projet|besoin|atelier|planning/i, "ClipboardDocumentListIcon"],
];
const FALLBACK = ["LightBulbIcon", "BookOpenIcon", "Cog6ToothIcon"];

/** Registre statique des icônes : choisir une icône par clé évite de créer un composant pendant le rendu. */
const GLYPHS: Record<string, Icon> = {
  ArchiveBoxIcon, ArrowPathIcon, ArrowsRightLeftIcon, BeakerIcon, BookOpenIcon, ChatBubbleBottomCenterTextIcon,
  CheckBadgeIcon, CheckCircleIcon, CircleStackIcon, ClipboardDocumentListIcon, CodeBracketIcon, Cog6ToothIcon,
  ExclamationTriangleIcon, IdentificationIcon, LightBulbIcon, PaintBrushIcon, PuzzlePieceIcon, ReceiptPercentIcon,
  ServerStackIcon, ShieldCheckIcon, ShoppingBagIcon, ShoppingCartIcon, UsersIcon,
}; // prettier-ignore
const COLORS = ["#714b67", "#017e84", "#b45309", "#2563eb", "#7c3aed", "#0f766e"];

function iconKey(slide: Slide, index: number): string {
  if (slide.kind === "practice") return "CheckCircleIcon";
  if (slide.kind === "mistake") return "ExclamationTriangleIcon";
  if (slide.kind === "client") return "ChatBubbleBottomCenterTextIcon";
  return ICONS.find(([re]) => re.test(slide.title))?.[1] ?? FALLBACK[index % FALLBACK.length];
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

const TONES: Record<"practice" | "mistake" | "client", { Icon: Icon; card: string; icon: string }> = {
  practice: { Icon: CheckCircleIcon, card: "border-ok/40 bg-ok/10", icon: "text-ok" },
  mistake: { Icon: ExclamationTriangleIcon, card: "border-bad/40 bg-bad/10", icon: "text-bad" },
  client: { Icon: ChatBubbleBottomCenterTextIcon, card: "border-brand/40 bg-brand/10", icon: "text-brand" },
};

function ToneList({ items, tone }: { items: string[]; tone: "practice" | "mistake" | "client" }) {
  const { Icon, card, icon } = TONES[tone];
  return (
    <ul className="mt-4 space-y-3">
      {items.map((item, j) => (
        <li key={j} className={`flex gap-3 rounded-2xl border p-4 text-lg leading-relaxed ${card}`}>
          <Icon aria-hidden className={`mt-0.5 h-6 w-6 shrink-0 ${icon}`} />
          <span className={tone === "client" ? "italic" : ""}>{inline(item)}</span>
        </li>
      ))}
    </ul>
  );
}

function Steps({ items, color }: { items: string[]; color: string }) {
  return (
    <ol className="mt-4 space-y-3">
      {items.map((item, i) => (
        <li key={i} className="flex gap-4 rounded-2xl border border-border bg-background/60 p-4">
          <span
            aria-hidden
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-base font-extrabold text-white shadow"
            style={{ background: color }}
          >
            {i + 1}
          </span>
          <span className="pt-1 text-lg leading-relaxed">{inline(item)}</span>
        </li>
      ))}
    </ol>
  );
}

function SlideBody({ slide, index }: { slide: Slide; index: number }) {
  const color = COLORS[index % COLORS.length];
  const tone = slide.kind === "practice" || slide.kind === "mistake" || slide.kind === "client" ? slide.kind : null;
  const body: ReactNode[] = slide.blocks.map((block, i) => {
    if (block.kind === "steps") return <Steps key={i} items={block.items} color={color} />;
    if (block.kind === "list") {
      if (tone) return <ToneList key={i} items={block.items} tone={tone} />;
      return slide.kind === "recap" ? (
        <ul key={i} className="mt-4 space-y-3">
          {block.items.map((item, j) => (
            <li key={j} className="flex gap-3 rounded-2xl border border-ok/40 bg-ok/10 p-4 text-lg leading-relaxed">
              <CheckCircleIcon aria-hidden className="mt-0.5 h-6 w-6 shrink-0 text-ok" />
              <span>{inline(item)}</span>
            </li>
          ))}
        </ul>
      ) : (
        <Cards key={i} items={block.items} color={color} />
      );
    }
    if (isFlow(block.text)) return <Flow key={i} text={block.text} color={color} />;
    if (tone === "client") {
      return (
        <blockquote key={i} className="mt-4 rounded-2xl border-l-4 border-brand bg-brand/10 p-5 text-xl leading-relaxed italic">
          {inline(block.text)}
        </blockquote>
      );
    }
    if (isVersionNote(block.text)) {
      return (
        <p key={i} className="mt-4 flex gap-3 rounded-2xl border border-accent/50 bg-accent/10 p-4 text-base leading-relaxed">
          <ArrowsRightLeftIcon aria-hidden className="mt-0.5 h-6 w-6 shrink-0 text-accent" />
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

const BADGE: Record<Exclude<Kind, "normal">, { label: string; cls: string }> = {
  recap: { label: "À retenir", cls: "bg-ok/15 text-ok" },
  practice: { label: "Bonne pratique", cls: "bg-ok/15 text-ok" },
  mistake: { label: "Erreur à éviter", cls: "bg-bad/15 text-bad" },
  client: { label: "Expliquer au client", cls: "bg-brand/15 text-brand" },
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
  const SlideIcon = GLYPHS[slide ? iconKey(slide, index) : "LightBulbIcon"];
  const badge = slide && slide.kind !== "normal" ? BADGE[slide.kind] : null;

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
              {slides.map((s, i) => {
                const ItemIcon = GLYPHS[iconKey(s, i)];
                return (
                  <li key={i}>
                    <button
                      type="button"
                      onClick={() => go(i + 1)}
                      className="flex w-full items-center gap-3 rounded-xl border border-border p-3 text-left text-base transition hover:border-brand hover:bg-brand/5"
                    >
                      <ItemIcon aria-hidden className="h-6 w-6 shrink-0 text-brand" />
                      {s.title}
                    </button>
                  </li>
                );
              })}
            </ol>
          </div>
        )}
        {slide && (
          <div key={index} className="[animation:fade-up_0.3s_ease-out_both]">
            <div className="flex items-center gap-4">
              <span
                aria-hidden
                className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl text-white shadow-lg"
                style={{ background: `linear-gradient(135deg, ${color}, #017e84)` }}
              >
                <SlideIcon className="h-9 w-9" />
              </span>
              <div>
                {badge && (
                  <span className={`mb-1 inline-block rounded-full px-3 py-0.5 text-xs font-bold ${badge.cls}`}>
                    {badge.label}
                  </span>
                )}
                <h2 className="text-3xl leading-tight font-bold sm:text-4xl">{slide.title}</h2>
              </div>
            </div>
            <SlideBody slide={slide} index={index} />
          </div>
        )}
        {index === last && (
          <div className="flex min-h-[48vh] flex-col items-center justify-center text-center">
            <span className="flex h-20 w-20 items-center justify-center rounded-3xl bg-gradient-to-br from-brand to-teal text-white shadow-xl">
              <CheckBadgeIcon aria-hidden className="h-11 w-11" />
            </span>
            <h2 className="mt-5 text-3xl font-bold">Cours terminé</h2>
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
