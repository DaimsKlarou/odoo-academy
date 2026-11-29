"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useSession } from "@/lib/session";

/** Réservé aux apprenants connectés : sinon, renvoie vers la connexion puis revient ici. */
export function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user, loading } = useSession();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!loading && !user) router.replace(`/connexion?suite=${encodeURIComponent(pathname)}`);
  }, [loading, user, router, pathname]);

  if (loading || !user) {
    return <p className="px-4 py-16 text-center text-sm text-muted">Chargement…</p>;
  }
  return <>{children}</>;
}
