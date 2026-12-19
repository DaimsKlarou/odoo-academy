"use client";

/**
 * Lecteur de cours, présenté comme un lecteur vidéo : la diapositive dans un cadre 16:9, deux grandes
 * flèches sur les côtés (diapo précédente / suivante), une barre de contrôle dessous (position, progression
 * cliquable, mode large, plein écran). Clavier ← →, glissement du doigt sur mobile.
 * Diapositives : 0 = titre, 1..n = intertitres « ## », n+1 = fin (le serveur compte n+1 diapos pour le
 * temps de lecture minimal). La mise en page des diapositives est dans slide-layouts.tsx.
 */
import {
  ArrowsPointingInIcon,
  ArrowsPointingOutIcon,
  ArrowsRightLeftIcon,
  CheckBadgeIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
} from "@heroicons/react/24/outline";
import { useCallback, useEffect, useRef, useState } from "react";
import { type Slide, SlideView, TitleView, accentOf } from "@/components/slide-layouts";

export { parseSlides, type Slide } from "@/components/slide-layouts";

/** Libellé court d'une diapositive (notes, barre de progression). */
export function slideLabel(slides: Slide[], index: number): string {
  if (index <= 0) return "Titre";
  if (index > slides.length) return "Fin du cours";
  return `Diapo ${index} · ${slides[index - 1].title}`;
}

type Props = {
  title: string;
  module: string;
  minutes: number;
  xp: number;
  slides: Slide[];
  index: number;
  onIndex: (index: number) => void;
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
  slides,
  index,
  onIndex,
  alreadyRead,
  minSeconds,
  onFinish,
  finishLabel,
  busy,
  error,
}: Props) {
  const last = slides.length + 1;
  const rootRef = useRef<HTMLDivElement>(null);
  const touchX = useRef<number | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const [wide, setWide] = useState(false);
  const [full, setFull] = useState(false);
  // Sens de l'animation : la diapo arrive par la droite quand on avance, par la gauche quand on recule.
  const [shown, setShown] = useState({ index, dir: "next" as "next" | "prev" });
  if (shown.index !== index) setShown({ index, dir: index >= shown.index ? "next" : "prev" });

  useEffect(() => {
    const timer = setInterval(() => setElapsed((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  const go = useCallback((to: number) => onIndex(Math.max(0, Math.min(last, to))), [last, onIndex]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && (["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) || target.isContentEditable)) return;
      if (e.key === "ArrowRight") go(index + 1);
      else if (e.key === "ArrowLeft") go(index - 1);
      else if (e.key === "Escape" && wide) setWide(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, index, wide]);

  useEffect(() => {
    const onChange = () => setFull(document.fullscreenElement === rootRef.current);
    document.addEventListener("fullscreenchange", onChange);
    return () => document.removeEventListener("fullscreenchange", onChange);
  }, []);

  function toggleFull() {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void rootRef.current?.requestFullscreen?.();
  }

  const wait = alreadyRead ? 0 : Math.max(0, minSeconds - elapsed);
  const slide = index >= 1 && index <= slides.length ? slides[index - 1] : null;
  const accent = accentOf(slide, index);
  const expanded = wide || full;
  const label = slideLabel(slides, index);

  return (
    <div
      ref={rootRef}
      className={
        full
          ? "flex h-full flex-col bg-background p-3"
          : wide
            ? "fixed inset-0 z-[100] flex flex-col bg-background p-2 sm:p-4"
            : "mx-auto w-full max-w-6xl px-3 pt-3 sm:px-4"
      }
    >
      {/* La scène : cadre de la diapositive */}
      <div
        className={`relative overflow-hidden rounded-2xl border border-border bg-surface shadow-xl shadow-slate-900/10 ${
          expanded ? "min-h-0 flex-1" : "h-[72dvh] md:aspect-video md:h-auto md:max-h-[calc(100dvh-10rem)] md:min-h-[30rem]"
        }`}
        onTouchStart={(e) => (touchX.current = e.touches[0].clientX)}
        onTouchEnd={(e) => {
          if (touchX.current === null) return;
          const dx = e.changedTouches[0].clientX - touchX.current;
          touchX.current = null;
          if (Math.abs(dx) > 60) go(index + (dx < 0 ? 1 : -1));
        }}
      >
        {/* Décor : deux halos de la charte qui dérivent lentement */}
        <span aria-hidden className={`anim-float pointer-events-none absolute -top-32 -right-24 h-80 w-80 rounded-full blur-3xl ${accent.glow}`} />
        <span aria-hidden className="anim-float-slow pointer-events-none absolute -bottom-36 -left-28 h-80 w-80 rounded-full bg-teal/10 blur-3xl" />

        <div id="lesson-content" className="absolute inset-0 overflow-y-auto overscroll-contain">
          <div
            key={index}
            className={`${shown.dir === "next" ? "anim-next" : "anim-prev"} relative flex min-h-full flex-col justify-center px-9 py-7 sm:px-20 sm:py-10`}
          >
            {index === 0 && <TitleView title={title} module={module} minutes={minutes} xp={xp} slides={slides} onGo={go} />}
            {slide && <SlideView slide={slide} index={index} total={slides.length} />}
            {index === last && (
              <div className="flex flex-col items-center text-center">
                <span className="relative flex h-24 w-24 items-center justify-center">
                  <span aria-hidden className="anim-ping absolute inset-0 rounded-3xl bg-ok/30" />
                  <span className="anim-pop relative flex h-24 w-24 items-center justify-center rounded-3xl bg-gradient-to-br from-brand to-teal text-white shadow-xl dark:text-background">
                    <CheckBadgeIcon aria-hidden className="h-14 w-14" />
                  </span>
                </span>
                <h2 className="anim-rise mt-6 text-3xl font-extrabold sm:text-4xl">Cours terminé</h2>
                <p className="anim-rise mt-2 max-w-md text-lg text-muted">
                  Place aux exercices : ils vérifient ce que vous avez retenu et valident la leçon.
                </p>
                {error && <p className="mt-3 text-sm text-bad">{error}</p>}
                <button
                  type="button"
                  className="btn-primary anim-rise mt-7 px-6 py-3 text-lg"
                  disabled={wait > 0 || busy}
                  onClick={onFinish}
                >
                  {wait > 0 ? `Encore ${wait} s de lecture…` : busy ? "Un instant…" : finishLabel}
                </button>
                {wait > 0 && (
                  <p className="mt-2 text-xs text-muted">Relisez les diapositives : les exercices s&apos;ouvrent après la lecture.</p>
                )}
              </div>
            )}
          </div>
        </div>
        {/* Fondu en bas du cadre : signale qu'une diapo longue se poursuit en défilant */}
        <span aria-hidden className="pointer-events-none absolute inset-x-0 bottom-0 h-8 bg-gradient-to-t from-surface to-transparent" />

        {/* Grandes flèches latérales */}
        <button
          type="button"
          onClick={() => go(index - 1)}
          disabled={index === 0}
          aria-label="Diapositive précédente"
          className="absolute top-1/2 left-0 z-10 flex h-12 w-7 -translate-y-1/2 items-center justify-center rounded-r-xl bg-brand text-white shadow-lg transition-all hover:w-9 focus-visible:ring-4 focus-visible:ring-brand/30 disabled:pointer-events-none disabled:opacity-0 sm:h-16 sm:w-11 sm:hover:w-12 dark:text-background"
        >
          <ChevronLeftIcon className="h-5 w-5 sm:h-6 sm:w-6" strokeWidth={2.5} />
        </button>
        <button
          type="button"
          onClick={() => go(index + 1)}
          disabled={index === last}
          aria-label="Diapositive suivante"
          className="absolute top-1/2 right-0 z-10 flex h-12 w-7 -translate-y-1/2 items-center justify-center rounded-l-xl bg-brand text-white shadow-lg transition-all hover:w-9 focus-visible:ring-4 focus-visible:ring-brand/30 disabled:pointer-events-none disabled:opacity-0 sm:h-16 sm:w-11 sm:hover:w-12 dark:text-background"
        >
          <ChevronRightIcon className="h-5 w-5 sm:h-6 sm:w-6" strokeWidth={2.5} />
        </button>
      </div>

      {/* Barre de contrôle, comme sous une vidéo */}
      <div className="mt-2 flex items-center gap-2 rounded-xl border border-border bg-surface px-2 py-1.5 shadow-sm sm:gap-3 sm:px-3">
        <span className="shrink-0 font-mono text-xs font-semibold text-muted">
          {index + 1} / {last + 1}
        </span>
        <span className="hidden max-w-[18rem] min-w-0 shrink truncate text-sm font-medium lg:block">{label}</span>
        <div className="flex min-w-0 flex-1 items-center gap-1" role="group" aria-label="Diapositives du cours">
          {Array.from({ length: last + 1 }, (_, i) => (
            <button
              key={i}
              type="button"
              onClick={() => go(i)}
              aria-label={`Aller à : ${slideLabel(slides, i)}`}
              aria-current={i === index ? "step" : undefined}
              title={slideLabel(slides, i)}
              className="group flex h-6 min-w-0 flex-1 items-center"
            >
              <span
                className={`w-full rounded-full transition-all group-hover:h-2.5 ${
                  i < index ? "h-1.5 bg-brand" : i === index ? "h-2.5 bg-gradient-to-r from-brand to-teal" : "h-1.5 bg-border"
                }`}
              />
            </button>
          ))}
        </div>
        {!full && (
          <button
            type="button"
            onClick={() => setWide((w) => !w)}
            aria-pressed={wide}
            aria-label={wide ? "Quitter le mode large" : "Mode large"}
            title={wide ? "Quitter le mode large (Échap)" : "Mode large"}
            className="rounded-lg p-1.5 text-muted transition hover:bg-brand/10 hover:text-brand"
          >
            <ArrowsRightLeftIcon className="h-5 w-5" />
          </button>
        )}
        <button
          type="button"
          onClick={toggleFull}
          aria-label={full ? "Quitter le plein écran" : "Plein écran"}
          title={full ? "Quitter le plein écran" : "Plein écran"}
          className="rounded-lg p-1.5 text-muted transition hover:bg-brand/10 hover:text-brand"
        >
          {full ? <ArrowsPointingInIcon className="h-5 w-5" /> : <ArrowsPointingOutIcon className="h-5 w-5" />}
        </button>
      </div>
      <p className="sr-only" aria-live="polite">
        {label}
      </p>
    </div>
  );
}
