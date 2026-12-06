"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useId } from "react";
import { NotificationBell } from "@/components/notification-bell";
import { usePopover } from "@/components/use-popover";
import { UserAvatar } from "@/components/user-avatar";
import { useSession } from "@/lib/session";

const ITEM = "block w-full rounded-lg px-3 py-2 text-left text-foreground hover:bg-border/50 focus-visible:bg-border/50 focus-visible:outline-none";

export function UserMenu() {
  const { user, loading, logout } = useSession();
  const router = useRouter();
  const { open, setOpen, rootRef, buttonRef } = usePopover();
  const panelId = useId();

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
      {/* La cloche prend la place de l'ancien nom affiché : messages et, bientôt, défis entre utilisateurs. */}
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
