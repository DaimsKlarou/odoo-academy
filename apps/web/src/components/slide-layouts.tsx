/**
 * Mise en page « présentation » des diapositives d'un cours.
 *
 * Le contenu reste le Markdown des leçons (une diapositive par intertitre « ## ») ; c'est l'affichage qui
 * le rend visuel, sans réécrire les leçons :
 *   - un paragraphe long est découpé en phrases : la première devient l'accroche, les suivantes des points
 *     qui apparaissent l'un après l'autre ; « Correctif : … », « Symptôme : … » deviennent des étiquettes ;
 *   - listes en cartes, étapes en frise, flux « A → B → C » en schéma, « À retenir » en liste cochée,
 *     « Erreur à éviter » en ✗ / ✓, « Au client » en bulles de dialogue.
 * Rendu React pur (aucun HTML injecté) ; animations en classes CSS (globals.css), coupées par le réglage
 * « réduire les animations ».
 */
import {
  ArchiveBoxIcon,
  ArrowPathIcon,
  ArrowsRightLeftIcon,
  BeakerIcon,
  BookOpenIcon,
  CalculatorIcon,
  ChatBubbleBottomCenterTextIcon,
  CheckBadgeIcon,
  CheckCircleIcon,
  CircleStackIcon,
  ClipboardDocumentListIcon,
  ClockIcon,
  CodeBracketIcon,
  Cog6ToothIcon,
  ExclamationTriangleIcon,
  IdentificationIcon,
  LightBulbIcon,
  PaintBrushIcon,
  PresentationChartBarIcon,
  PuzzlePieceIcon,
  ReceiptPercentIcon,
  ServerStackIcon,
  ShieldCheckIcon,
  ShoppingBagIcon,
  ShoppingCartIcon,
  SparklesIcon,
  UserCircleIcon,
  UsersIcon,
  XCircleIcon,
} from "@heroicons/react/24/outline";
import type { ComponentType, ReactNode, SVGProps } from "react";
import { KairosLogo } from "@/components/kairos-logo";
import { inline } from "@/components/lesson-content";

type Icon = ComponentType<SVGProps<SVGSVGElement>>;
type Block = { kind: "p"; text: string } | { kind: "list"; items: string[] } | { kind: "steps"; items: string[] };
export type Kind = "normal" | "recap" | "practice" | "mistake" | "client";
export type Slide = { title: string; blocks: Block[]; kind: Kind };

function kindOf(title: string): Kind {
  if (/^(à retenir|a retenir|récapitul)/i.test(title)) return "recap";
  if (/^bonnes? pratiques?/i.test(title)) return "practice";
  if (/^(erreurs?|pièges?)(\s|$)/i.test(title)) return "mistake";
  if (/^(au client|expliquer au client|comment l['’]expliquer|discours client)/i.test(title)) return "client";
  return "normal";
}

/** Découpe le Markdown d'une leçon : une diapositive par « ## » (le serveur compte les diapos de la même façon). */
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
  [/exemple chiffré|calcul|montant|prix/i, "CalculatorIcon"],
  [/version|17|18|19/i, "ArrowsRightLeftIcon"],
  [/sécurit|droit|accès|groupe|règle/i, "ShieldCheckIcon"],
  [/erreur|piège|bug|débog|traceback/i, "ExclamationTriangleIcon"],
  [/base de données|postgres|table|index|sql/i, "CircleStackIcon"],
  [/api|json|http|contrôleur|requête/i, "CodeBracketIcon"],
  [/docker|serveur|déploi|production|proxy|sauvegarde/i, "ServerStackIcon"],
  [/test|recette|valid/i, "BeakerIcon"],
  [/mécanisme|fonctionne|principe/i, "Cog6ToothIcon"],
  [/réapprovision|route|flux|livraison directe|cycle/i, "ArrowPathIcon"],
  [/facture|avoir|paiement|compta|écriture|taxe/i, "ReceiptPercentIcon"],
  [/stock|entrepôt|inventaire|emplacement|réception/i, "ArchiveBoxIcon"],
  [/vente|devis|commande|client/i, "ShoppingCartIcon"],
  [/achat|fournisseur/i, "ShoppingBagIcon"],
  [/employé|contrat|congé|présence|paie|recrut/i, "UsersIcon"],
  [/contact|société|adresse|fiche/i, "IdentificationIcon"],
  [/modèle|champ|orm|python|classe/i, "PuzzlePieceIcon"],
  [/vue|xml|menu|owl|composant/i, "PaintBrushIcon"],
  [/rapport|analyse|tableau de bord|indicateur/i, "PresentationChartBarIcon"],
  [/projet|besoin|atelier|planning/i, "ClipboardDocumentListIcon"],
];
const FALLBACK = ["LightBulbIcon", "BookOpenIcon", "SparklesIcon"];

/** Registre statique des icônes : choisir une icône par clé évite de créer un composant pendant le rendu. */
export const GLYPHS: Record<string, Icon> = {
  ArchiveBoxIcon, ArrowPathIcon, ArrowsRightLeftIcon, BeakerIcon, BookOpenIcon, CalculatorIcon,
  ChatBubbleBottomCenterTextIcon, CheckBadgeIcon, CheckCircleIcon, CircleStackIcon, ClipboardDocumentListIcon,
  CodeBracketIcon, Cog6ToothIcon, ExclamationTriangleIcon, IdentificationIcon, LightBulbIcon, PaintBrushIcon,
  PresentationChartBarIcon, PuzzlePieceIcon, ReceiptPercentIcon, ServerStackIcon, ShieldCheckIcon, ShoppingBagIcon,
  ShoppingCartIcon, SparklesIcon, UsersIcon,
}; // prettier-ignore

export function iconKey(slide: Slide, index: number): string {
  if (slide.kind === "practice") return "CheckCircleIcon";
  if (slide.kind === "mistake") return "ExclamationTriangleIcon";
  if (slide.kind === "client") return "ChatBubbleBottomCenterTextIcon";
  return ICONS.find(([re]) => re.test(slide.title))?.[1] ?? FALLBACK[index % FALLBACK.length];
}

/** Couleurs de la charte Kairos, en classes Tailwind (pas d'attribut style : la CSP les interdit). */
export type Accent = { tile: string; text: string; soft: string; border: string; solid: string; glow: string };
const ACCENTS: Accent[] = [
  { tile: "from-brand to-teal", text: "text-brand", soft: "bg-brand/10", border: "border-brand/30", solid: "bg-brand", glow: "bg-brand/15" },
  { tile: "from-teal to-brand", text: "text-teal", soft: "bg-teal/10", border: "border-teal/30", solid: "bg-teal", glow: "bg-teal/15" },
  { tile: "from-accent to-brand", text: "text-accent", soft: "bg-accent/10", border: "border-accent/30", solid: "bg-accent", glow: "bg-accent/15" },
]; // prettier-ignore
const GREEN: Accent = { tile: "from-ok to-teal", text: "text-ok", soft: "bg-ok/10", border: "border-ok/30", solid: "bg-ok", glow: "bg-ok/15" };
const KIND_ACCENT: Partial<Record<Kind, Accent>> = {
  recap: GREEN,
  practice: GREEN,
  mistake: { tile: "from-bad to-accent", text: "text-bad", soft: "bg-bad/10", border: "border-bad/30", solid: "bg-bad", glow: "bg-bad/10" },
};
export function accentOf(slide: Slide | null, index: number): Accent {
  return (slide && KIND_ACCENT[slide.kind]) ?? ACCENTS[index % ACCENTS.length];
}

const BADGE: Record<Exclude<Kind, "normal">, { label: string; cls: string }> = {
  recap: { label: "À retenir", cls: "bg-ok/15 text-ok" },
  practice: { label: "Bonne pratique", cls: "bg-ok/15 text-ok" },
  mistake: { label: "Erreur à éviter", cls: "bg-bad/15 text-bad" },
  client: { label: "Expliquer au client", cls: "bg-brand/15 text-brand" },
};

/* ---------- Découpage du texte ---------- */

/** Phrases d'un paragraphe (fin de phrase suivie d'une majuscule ou d'un guillemet ouvrant). */
function sentences(text: string): string[] {
  return text
    .split(/(?<=[.!?»])\s+(?=[A-ZÀÂÄÇÉÈÊËÎÏÔÖÙÛÜ«"])/)
    .map((s) => s.trim())
    .filter(Boolean);
}

/** « Correctif : passer par … » → étiquette « Correctif » + texte. */
function labeled(sentence: string): { label: string; rest: string } | null {
  const m = sentence.match(/^([A-ZÀ-Ý][^:.!?`*«]{1,30}?)\s?:\s+(.+)$/);
  if (!m || m[1].trim().split(/\s+/).length > 4) return null;
  return { label: m[1].trim(), rest: m[2] };
}

function labelTone(label: string): string {
  if (/correctif|solution|bon réflexe|à faire|astuce|conseil|résultat/i.test(label)) return "bg-ok/15 text-ok";
  if (/symptôme|risque|conséquence|attention|piège|erreur/i.test(label)) return "bg-bad/15 text-bad";
  if (/exemple|cas|chiffre/i.test(label)) return "bg-accent/15 text-accent";
  return "bg-brand/15 text-brand";
}

function isFlow(text: string): boolean {
  // Flux court de type « Devis → Commande → Facture » ; une phrase contenant un chemin de menu reste un texte.
  return text.length < 130 && !text.includes("**") && (text.match(/ (→|›) /g)?.length ?? 0) >= 2;
}

function isVersionNote(text: string): boolean {
  return /\b(odoo )?1[789]\b.*\b1[789]\b/i.test(text) && /(version|diff|depuis|à partir|en 1[789])/i.test(text);
}

/** « **Libellé** : texte » en tête d'élément de liste. */
function headed(item: string): { head: string; rest: string } | null {
  const m = item.match(/^\*\*(.+?)\*\*\s*[:\-—]?\s*(.*)$/);
  return m ? { head: m[1], rest: m[2] } : null;
}

/* ---------- Blocs visuels ---------- */

function Flow({ text, accent }: { text: string; accent: Accent }) {
  const steps = text.split(/ (?:→|›) /);
  return (
    <ol className="stagger mt-6 flex flex-wrap items-center gap-x-1 gap-y-3" aria-label="Enchaînement">
      {steps.map((step, i) => (
        <li key={i} className="flex items-center gap-1">
          <span
            className={`rounded-2xl border-2 ${accent.border} ${accent.soft} px-4 py-3 text-base font-bold shadow-sm sm:text-lg ${
              i === steps.length - 1 ? accent.text : ""
            }`}
          >
            {inline(step)}
          </span>
          {i < steps.length - 1 && (
            <span aria-hidden className={`flex w-9 items-center ${accent.text}`}>
              <span className="anim-draw-x h-0.5 flex-1 bg-current" />
              <span className="-ml-px h-0 w-0 border-y-[6px] border-l-[9px] border-y-transparent border-l-current" />
            </span>
          )}
        </li>
      ))}
    </ol>
  );
}

function Points({ items, accent }: { items: string[]; accent: Accent }) {
  return (
    <ul className="stagger mt-5 space-y-3">
      {items.map((s, i) => {
        const l = labeled(s);
        return (
          <li
            key={i}
            className={`flex gap-x-3 gap-y-1 text-base leading-relaxed sm:text-lg ${l ? "flex-col items-start sm:flex-row" : "items-start"}`}
          >
            {l ? (
              <span className={`mt-0.5 shrink-0 rounded-lg px-2.5 py-0.5 text-sm font-bold ${labelTone(l.label)}`}>{l.label}</span>
            ) : (
              <span aria-hidden className={`mt-2 h-2.5 w-2.5 shrink-0 rotate-45 rounded-sm sm:mt-2.5 ${accent.solid}`} />
            )}
            <span>{inline(l ? l.rest : s)}</span>
          </li>
        );
      })}
    </ul>
  );
}

/** Paragraphe : accroche en grand puis points ; court, il reste une phrase lisible. */
function Prose({ text, lead, slide, accent }: { text: string; lead: boolean; slide: Slide; accent: Accent }) {
  if (isFlow(text)) return <Flow text={text} accent={accent} />;
  if (slide.kind === "client") return <Bubbles items={sentences(text)} />;
  if (isVersionNote(text)) {
    return (
      <p className="anim-rise mt-5 flex gap-3 rounded-2xl border border-accent/40 bg-accent/10 p-4 text-lg leading-relaxed">
        <ArrowsRightLeftIcon aria-hidden className="mt-1 h-6 w-6 shrink-0 text-accent" />
        <span>{inline(text)}</span>
      </p>
    );
  }
  const parts = sentences(text);
  const first = lead && !labeled(parts[0]) ? parts[0] : null;
  const rest = first ? parts.slice(1) : parts;
  return (
    <>
      {first &&
        (slide.kind === "mistake" ? (
          <p className="anim-rise mt-5 flex gap-3 rounded-2xl border border-bad/30 bg-bad/10 p-4 text-xl leading-snug font-semibold sm:text-2xl">
            <XCircleIcon aria-hidden className="mt-0.5 h-7 w-7 shrink-0 text-bad" />
            <span>{inline(first)}</span>
          </p>
        ) : (
          <p className="anim-rise mt-5 text-lg leading-snug font-semibold text-foreground sm:text-2xl">{inline(first)}</p>
        ))}
      {rest.length === 1 && !labeled(rest[0]) ? (
        <p className="anim-rise mt-4 text-lg leading-relaxed text-muted">{inline(rest[0])}</p>
      ) : (
        rest.length > 0 && <Points items={rest} accent={accent} />
      )}
    </>
  );
}

function Cards({ items, accent }: { items: string[]; accent: Accent }) {
  const twoCols = items.length > 1 && items.length <= 8 && items.every((it) => it.length < 170);
  return (
    <ul className={`stagger mt-5 grid gap-3 ${twoCols ? "sm:grid-cols-2" : ""}`}>
      {items.map((item, i) => {
        const h = headed(item);
        return (
          <li
            key={i}
            className="flex gap-3 rounded-2xl border border-border bg-background/70 p-4 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
          >
            <span
              aria-hidden
              className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br ${accent.tile} font-mono text-sm font-bold text-white shadow dark:text-background`}
            >
              {i + 1}
            </span>
            <span className="text-base leading-relaxed sm:text-[1.05rem]">
              {h ? (
                <>
                  <strong className="block text-lg">{inline(h.head)}</strong>
                  {h.rest && <span className="text-muted">{inline(h.rest)}</span>}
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

const TONE: Record<"recap" | "practice" | "mistake", { Icon: Icon; card: string; icon: string }> = {
  recap: { Icon: CheckCircleIcon, card: "border-ok/30 bg-ok/10", icon: "text-ok" },
  practice: { Icon: CheckCircleIcon, card: "border-ok/30 bg-ok/10", icon: "text-ok" },
  mistake: { Icon: XCircleIcon, card: "border-bad/30 bg-bad/10", icon: "text-bad" },
};

function Checklist({ items, tone }: { items: string[]; tone: "recap" | "practice" | "mistake" }) {
  const { Icon, card, icon } = TONE[tone];
  return (
    <ul className="stagger mt-5 space-y-3">
      {items.map((item, i) => {
        const h = headed(item);
        return (
          <li key={i} className={`flex gap-3 rounded-2xl border p-4 text-lg leading-relaxed ${card}`}>
            <Icon aria-hidden className={`anim-pop mt-0.5 h-7 w-7 shrink-0 ${icon}`} />
            <span>
              {h ? (
                <>
                  <strong>{inline(h.head)}</strong> {inline(h.rest)}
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

function Bubbles({ items }: { items: string[] }) {
  return (
    <div className="mt-6 flex items-start gap-3">
      <span aria-hidden className="anim-pop flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-brand/15 text-brand">
        <UserCircleIcon className="h-9 w-9" />
      </span>
      <ul className="stagger min-w-0 flex-1 space-y-2" aria-label="Ce que vous dites au client">
        {items.map((item, i) => (
          <li
            key={i}
            className={`w-fit max-w-full rounded-2xl bg-brand/10 px-4 py-3 text-lg leading-relaxed text-foreground ring-1 ring-brand/20 ${
              i === 0 ? "rounded-tl-sm" : ""
            }`}
          >
            {inline(item)}
          </li>
        ))}
      </ul>
    </div>
  );
}

const COLS = ["", "", "sm:grid-cols-2", "sm:grid-cols-3", "sm:grid-cols-4"];

function Steps({ items, accent }: { items: string[]; accent: Accent }) {
  const horizontal = items.length >= 2 && items.length <= 4 && items.every((it) => it.length < 80);
  if (horizontal) {
    return (
      <ol className={`stagger mt-8 grid gap-x-4 gap-y-7 ${COLS[items.length]}`}>
        {items.map((item, i) => (
          <li key={i} className="relative rounded-2xl border border-border bg-background/70 p-4 pt-7 shadow-sm">
            <span
              aria-hidden
              className={`absolute -top-4 left-4 flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br ${accent.tile} text-base font-extrabold text-white shadow-lg dark:text-background`}
            >
              {i + 1}
            </span>
            <span className="text-base leading-relaxed">{inline(item)}</span>
          </li>
        ))}
      </ol>
    );
  }
  return (
    <div className="relative mt-6">
      <span aria-hidden className="absolute top-3 bottom-3 left-[1.05rem] w-0.5 bg-border" />
      <span aria-hidden className={`anim-draw-y absolute top-3 bottom-3 left-[1.05rem] w-0.5 ${accent.solid}`} />
      <ol className="stagger relative space-y-3">
        {items.map((item, i) => (
          <li key={i} className="flex gap-4">
            <span
              aria-hidden
              className={`relative flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br ${accent.tile} text-base font-extrabold text-white shadow-md ring-4 ring-surface dark:text-background`}
            >
              {i + 1}
            </span>
            <span className="min-w-0 flex-1 rounded-2xl border border-border bg-background/70 px-4 py-3 text-base leading-relaxed shadow-sm sm:text-[1.05rem]">
              {inline(item)}
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}

/* ---------- Diapositives ---------- */

export function SlideView({ slide, index, total }: { slide: Slide; index: number; total: number }) {
  const accent = accentOf(slide, index);
  const SlideIcon = GLYPHS[iconKey(slide, index)];
  const badge = slide.kind !== "normal" ? BADGE[slide.kind] : null;
  const firstProse = slide.blocks.findIndex((b) => b.kind === "p");
  const body: ReactNode[] = slide.blocks.map((block, i) => {
    if (block.kind === "steps") return <Steps key={i} items={block.items} accent={accent} />;
    if (block.kind === "list") {
      if (slide.kind === "client") return <Bubbles key={i} items={block.items} />;
      if (slide.kind === "recap" || slide.kind === "practice" || slide.kind === "mistake") {
        return <Checklist key={i} items={block.items} tone={slide.kind} />;
      }
      return <Cards key={i} items={block.items} accent={accent} />;
    }
    return <Prose key={i} text={block.text} lead={i === firstProse} slide={slide} accent={accent} />;
  });
  return (
    <div className="slide-body">
      <div className="flex flex-col items-start gap-3 sm:flex-row sm:items-center sm:gap-5">
        <span
          aria-hidden
          className={`anim-pop flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br ${accent.tile} text-white shadow-lg sm:h-16 sm:w-16 dark:text-background`}
        >
          <SlideIcon className="h-7 w-7 sm:h-9 sm:w-9" />
        </span>
        <div className="anim-rise min-w-0">
          <p className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs font-bold tracking-widest text-muted">
              {String(index).padStart(2, "0")} / {String(total).padStart(2, "0")}
            </span>
            {badge && <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${badge.cls}`}>{badge.label}</span>}
          </p>
          <h2 className="mt-1 text-2xl leading-tight font-extrabold sm:text-4xl">{slide.title}</h2>
        </div>
      </div>
      {body}
    </div>
  );
}

export function TitleView({
  title,
  module,
  minutes,
  xp,
  slides,
  onGo,
}: {
  title: string;
  module: string;
  minutes: number;
  xp: number;
  slides: Slide[];
  onGo: (index: number) => void;
}) {
  return (
    <div className="grid grid-cols-1 items-center gap-8 lg:grid-cols-[1.15fr_1fr]">
      <div>
        <p className="anim-rise inline-flex items-center gap-2 rounded-full bg-brand/10 px-3 py-1 text-sm font-semibold text-brand">
          <KairosLogo className="h-5 w-5" />
          {module}
        </p>
        <h1 className="anim-rise mt-4 text-3xl leading-[1.1] font-extrabold sm:text-5xl">{title}</h1>
        <ul className="stagger mt-5 flex flex-wrap gap-2">
          <li className="chip px-3 py-1 text-sm">
            <ClockIcon aria-hidden className="h-4 w-4" /> {minutes} min
          </li>
          <li className="chip px-3 py-1 text-sm">
            <SparklesIcon aria-hidden className="h-4 w-4 text-accent" /> {xp} XP
          </li>
          <li className="chip px-3 py-1 text-sm">
            <PresentationChartBarIcon aria-hidden className="h-4 w-4" /> {slides.length} diapositives
          </li>
        </ul>
        <button type="button" className="btn-primary anim-rise mt-7 px-6 py-3 text-lg" onClick={() => onGo(1)}>
          Commencer le cours →
        </button>
      </div>
      <div className="anim-rise rounded-3xl border border-border bg-background/70 p-4 shadow-sm sm:p-5">
        <p className="label">Au programme</p>
        <ol className="stagger mt-3 grid grid-cols-1 gap-1">
          {slides.map((s, i) => {
            const ItemIcon = GLYPHS[iconKey(s, i + 1)];
            const accent = accentOf(s, i + 1);
            return (
              <li key={i}>
                <button
                  type="button"
                  onClick={() => onGo(i + 1)}
                  className="flex w-full items-center gap-3 rounded-xl px-2 py-1.5 text-left text-sm transition hover:bg-brand/10 sm:text-base"
                >
                  <span aria-hidden className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${accent.soft} ${accent.text}`}>
                    <ItemIcon className="h-4 w-4" />
                  </span>
                  <span className="min-w-0 truncate">{s.title}</span>
                </button>
              </li>
            );
          })}
        </ol>
      </div>
    </div>
  );
}
