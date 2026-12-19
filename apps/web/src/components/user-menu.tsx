"use client";

import { ChatBubbleLeftRightIcon } from "@heroicons/react/24/outline";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useId, useState } from "react";
import { NotificationBell } from "@/components/notification-bell";
import { usePopover } from "@/components/use-popover";
import { UserAvatar } from "@/components/user-avatar";
import { api } from "@/lib/api";
import { useSession } from "@/lib/session";

const UNREAD_POLL_MS = 30_000;

/** Messages non lus + demandes de connexion reçues : relève légère, mise à jour immédiate depuis la messagerie. */
function useUnread(active: boolean): number {
  const [count, setCount] = useState(0);
  useEffect(() => {
    if (!active) return;
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;
    const tick = async () => {
      try {
        const out = await api<{ messages: number; demandes: number }>("/messagerie/non-lus");
        if (!stopped) setCount(out.messages + out.demandes);
      } catch {
        // hors ligne : on garde le dernier compte
      }
      if (!stopped) timer = setTimeout(tick, UNREAD_POLL_MS);
    };
    const onUpdate = (e: Event) => {
      const d = (e as CustomEvent<{ messages: number; demandes: number }>).detail;
      setCount(d.messages + d.demandes);
    };
    tick();
    window.addEventListener("messagerie:non-lus", onUpdate);
    return () => {
      stopped = true;
      clearTimeout(timer);
      window.removeEventListener("messagerie:non-lus", onUpdate);
    };
  }, [active]);
  return count;
}

const ITEM = "block w-full rounded-lg px-3 py-2 text-left text-foreground hover:bg-border/50 focus-visible:bg-border/50 focus-visible:outline-none";

export function UserMenu() {
  const { user, loading, logout } = useSession();
  const router = useRouter();
  const pathname = usePathname();
  const { open, setOpen, rootRef, buttonRef } = usePopover();
  const panelId = useId();
  const unread = useUnread(Boolean(user));

  if (loading) return null;
  if (!user) {
    return (
      <Link href="/connexion" className="rounded-md bg-brand px-3 py-1.5 font-medium text-white dark:text-background">
        Connexion
      </Link>
    );
  }

  const close = () => setOpen(false);
  return (
    <div className="flex items-center gap-1.5">
      {/* Messagerie (messages privés, groupes, espaces de grade) avec le nombre de non-lus, puis la cloche. */}
      <Link
        href="/messagerie"
        aria-label={unread ? `Messagerie, ${unread} non lu${unread > 1 ? "s" : ""}` : "Messagerie"}
        title="Messagerie"
        aria-current={pathname.startsWith("/messagerie") ? "page" : undefined}
        className={`relative inline-flex h-9 w-9 items-center justify-center rounded-full transition hover:bg-border/50 hover:text-foreground focus-visible:ring-4 focus-visible:ring-brand/30 focus-visible:outline-none ${
          pathname.startsWith("/messagerie") ? "bg-brand/10 text-brand" : "text-muted"
        }`}
      >
        <ChatBubbleLeftRightIcon className="h-6 w-6" aria-hidden />
        {unread > 0 && (
          <span aria-hidden className="absolute -top-0.5 -right-0.5 grid h-[18px] min-w-[18px] place-items-center rounded-full bg-teal px-1 text-[10px] font-bold text-white ring-2 ring-background">
            {unread > 99 ? "99+" : unread}
          </span>
        )}
      </Link>
      <NotificationBell />
      <div ref={rootRef} className="relative">
        <button
          ref={buttonRef}
          type="button"
          aria-label={`Menu du compte de ${user.display_name}`}
          aria-expanded={open}
          aria-controls={open ? panelId : undefined}
          onClick={() => setOpen(!open)}
          className="rounded-full focus-visible:ring-4 focus-visible:ring-brand/30 focus-visible:outline-none"
        >
          <UserAvatar user={user} size={36} />
        </button>
        {open && (
          <div
            id={panelId}
            className="absolute top-full right-0 z-50 mt-2 w-64 overflow-hidden rounded-2xl border border-border bg-surface shadow-xl shadow-slate-900/10"
          >
            <div className="flex items-center gap-3 border-b border-border px-4 py-3">
              <UserAvatar user={user} size={40} />
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold">{user.display_name}</p>
                <p className="truncate text-xs text-muted">{user.email}</p>
              </div>
            </div>
            <div className="p-1.5 text-sm">
              <Link href="/reglages#photo" onClick={close} className={ITEM}>
                {user.avatar_version > 0 ? "Changer la photo" : "Ajouter une photo"}
              </Link>
              <Link href="/reglages" onClick={close} className={ITEM}>
                Réglages
              </Link>
              {user.role !== "apprenant" && (
                <Link href="/admin" onClick={close} className={ITEM}>
                  Console
                </Link>
              )}
              <div className="mt-1 border-t border-border pt-1">
                <button
                  type="button"
                  onClick={async () => {
                    close();
                    await logout();
                    router.push("/");
                  }}
                  className={ITEM}
                >
                  Déconnexion
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
