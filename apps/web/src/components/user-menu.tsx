"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useSession } from "@/lib/session";

export function UserMenu() {
  const { user, loading, logout } = useSession();
  const router = useRouter();

  if (loading) return null;
  if (!user) {
    return (
      <Link href="/connexion" className="rounded-md bg-brand px-3 py-1.5 font-medium text-white dark:text-background">
        Connexion
      </Link>
    );
  }
  return (
    <div className="flex items-center gap-3">
      <span className="hidden text-muted sm:inline">{user.display_name}</span>
      {user.role !== "apprenant" && (
        <Link href="/admin" className="text-muted hover:text-foreground">
          Console
        </Link>
      )}
      <button
        type="button"
        onClick={async () => {
          await logout();
          router.push("/");
        }}
        className="rounded-md border border-border px-3 py-1.5 text-muted hover:text-foreground"
      >
        Déconnexion
      </button>
    </div>
  );
}
