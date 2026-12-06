"use client";

import { BellIcon } from "@heroicons/react/24/outline";
import Link from "next/link";
import { useCallback, useEffect, useId, useState } from "react";
import { usePopover } from "@/components/use-popover";
import { api, type AppNotification, type NotificationsState } from "@/lib/api";

/** Intervalle de relève : léger pour un public d'apprenants ; à remplacer par du temps réel au-delà (voir docs). */
const POLL_MS = 30_000;

function field(payload: Record<string, unknown>, key: string): string {
  const value = payload[key];
  return typeof value === "string" ? value : "";
}

type View = { title: string; detail?: string; href?: string };

/** Texte et lien de chaque type de notification. Le type `defi` est prêt pour les défis entre utilisateurs. */
function describe(item: AppNotification): View {
  const p = item.payload;
  switch (item.kind) {
    case "grade":
      return {
        title: `Nouveau grade : ${field(p, "titre")}`,
        detail: "Un nouvel espace de discussion est ouvert.",
        href: "/campus",
      };
    case "certificat": {
      const numero = field(p, "numero");
      return {
        title: "Certificat obtenu",
        detail: numero,
        href: numero ? `/certificats/${encodeURIComponent(numero)}` : "/campus",
      };
    }
    case "mention":
      return {
        title: `${field(p, "auteur") || "Quelqu'un"} vous a mentionné`,
        detail: field(p, "extrait"),
        href: "/discussion",
      };
    case "defi":
      return { title: "Nouveau défi", detail: field(p, "titre") || undefined };
    default:
      return { title: "Nouvelle notification" };
  }
}

function when(iso: string): string {
  return new Date(iso).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

export function NotificationBell() {
  const { open, setOpen, rootRef, buttonRef } = usePopover();
  const panelId = useId();
  const [state, setState] = useState<NotificationsState | null>(null);
  const [failed, setFailed] = useState(false);

  const load = useCallback(async () => {
    try {
      setState(await api<NotificationsState>("/me/notifications?limit=20"));
    } catch {
      // Une coupure réseau passagère ne doit pas casser l'en-tête : on garde ce qu'on avait et on réessaie.
    }
  }, []);

  useEffect(() => {
    // Relève toutes les 30 s, seulement quand l'onglet est visible, et au retour sur l'onglet.
    const refresh = () => {
      if (document.visibilityState === "visible") void load();
    };
    refresh();
    const timer = window.setInterval(refresh, POLL_MS);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [load]);

  async function markAllRead() {
    setFailed(false);
    try {
      setState(await api<NotificationsState>("/me/notifications/lues", { method: "POST" }));
    } catch {
      setFailed(true);
    }
  }

  const unread = state?.unread ?? 0;
  const items = state?.items ?? [];
  const label = unread > 0 ? `Notifications, ${unread} non lue${unread > 1 ? "s" : ""}` : "Notifications";

  return (
    <div ref={rootRef} className="relative">
      <button
        ref={buttonRef}
        type="button"
        aria-label={label}
        aria-expanded={open}
        aria-controls={open ? panelId : undefined}
        onClick={() => {
          if (!open) void load();
          setOpen(!open);
        }}
        className="relative inline-flex h-9 w-9 items-center justify-center rounded-full text-muted transition hover:bg-border/50 hover:text-foreground focus-visible:ring-4 focus-visible:ring-brand/30 focus-visible:outline-none"
      >
        <BellIcon className="h-6 w-6" aria-hidden />
        {unread > 0 && (
          <span
            aria-hidden
            className="absolute -top-0.5 -right-0.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-bad px-1 text-[11px] leading-none font-semibold text-white dark:text-background"
          >
            {unread > 99 ? "99+" : unread}
          </span>
        )}
      </button>

      {open && (
        <div
          id={panelId}
          role="region"
          aria-label="Notifications"
          className="fixed inset-x-4 top-16 z-50 max-h-[70vh] overflow-y-auto rounded-2xl border border-border bg-surface shadow-xl shadow-slate-900/10 sm:absolute sm:inset-x-auto sm:top-full sm:right-0 sm:mt-2 sm:w-80"
        >
          <div className="flex items-center justify-between gap-3 border-b border-border px-4 py-3">
            <h2 className="text-sm font-semibold">Notifications</h2>
            <button
              type="button"
              onClick={markAllRead}
              disabled={unread === 0}
              className="text-xs font-medium text-brand hover:underline disabled:cursor-default disabled:opacity-50 disabled:no-underline"
            >
              Tout marquer comme lu
            </button>
          </div>
          {failed && (
            <p role="alert" className="px-4 py-2 text-xs text-bad">
              Action impossible pour le moment. Réessayez dans un instant.
            </p>
          )}
          {items.length === 0 ? (
            <p className="px-4 py-8 text-center text-sm text-muted">
              Rien de nouveau. Vos grades, certificats et mentions apparaîtront ici.
            </p>
          ) : (
            <ul className="divide-y divide-border">
              {items.map((item) => {
                const view = describe(item);
                const content = (
                  <>
                    <span
                      aria-hidden
                      className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${item.read ? "bg-transparent" : "bg-brand"}`}
                    />
                    <span className="min-w-0 flex-1">
                      {!item.read && <span className="sr-only">Non lue. </span>}
                      <span className={`block text-sm ${item.read ? "text-muted" : "font-semibold"}`}>{view.title}</span>
                      {view.detail && <span className="mt-0.5 block truncate text-xs text-muted">{view.detail}</span>}
                      <time dateTime={item.created_at} className="mt-1 block text-xs text-muted">
                        {when(item.created_at)}
                      </time>
                    </span>
                  </>
                );
                const row = "flex gap-3 px-4 py-3";
                return (
                  <li key={item.id}>
                    {view.href ? (
                      <Link href={view.href} onClick={() => setOpen(false)} className={`${row} hover:bg-border/40`}>
                        {content}
                      </Link>
                    ) : (
                      <div className={row}>{content}</div>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
